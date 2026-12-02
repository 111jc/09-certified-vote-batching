"""Run warm, paired inference. Numbered blocks are persisted only after successful runs."""
import argparse
import concurrent.futures as futures
from contextlib import contextmanager
import queue
import random
import time
from collections import defaultdict
from pathlib import Path
from .gpu import Monitor
from .io_utils import ROOT, digest, lines, read_json, write_json, write_lines
from .scheduler import Dispatcher
from .service import Service
from .votes import first_stop

def signature(row):
    return (row["raw"], row["answer"], row["tokens"], row["token_ids"], row["stop_type"])

def result_questions(plan):
    return {qid: dict(winner=q.winner, issued=q.issued, prefix=q.decision_prefix, decision_s=q.decision_s)
            for qid, q in plan.questions.items()}

def run_block(service, pool, monitor, items, k, method):
    cfg = service.cfg
    plan = Dispatcher(list(items), k, cfg["slots"], method)
    done = queue.Queue()
    jobs = []
    issued_at = {}
    start = time.perf_counter()
    def receive_future(ticket, future):
        done.put((ticket, future, time.perf_counter()))
    while True:
        while (ticket := plan.issue()) is not None:
            slot, qid, index = ticket
            issued_at[ticket] = time.perf_counter() - start
            job = pool.submit(service.generate, slot, items[qid], index)
            job.add_done_callback(lambda fut, t=ticket: receive_future(t, fut))
        if not plan.owners:
            break
        ticket, job, arrived = done.get(timeout=100)
        slot, qid, index = ticket
        row = job.result()
        received = time.perf_counter() - start
        committed = plan.receive(slot, qid, index, row["answer"], received)
        jobs.append(dict(**row, start_s=issued_at.pop(ticket), end_s=arrived-start,
                         received_s=received, committed=committed))
    plan.finish()
    end = time.perf_counter()
    return dict(k=k, slots=cfg["slots"], policy=method, elapsed_s=end-start,
                questions=result_questions(plan), jobs=jobs, gpu=monitor.window(start, end),
                gpu_errors=monitor.errors.copy())

def collect(phase, cfg_path, data, output):
    cfg = read_json(cfg_path)
    rows = lines(data / "questions.jsonl")
    groups = defaultdict(dict)
    for q in rows:
        if q["split"] == phase:
            groups[q["block"]][q["qid"]] = q
    bank_dir, live_dir = output / "bank" / phase, output / "live" / phase
    bank_dir.mkdir(parents=True, exist_ok=True)
    live_dir.mkdir(parents=True, exist_ok=True)
    fingerprint = digest(cfg_path.read_text(encoding="utf8") + (data / "questions.jsonl").read_text(encoding="utf8"))
    identity = output / "identity.json"
    if identity.exists() and read_json(identity)["sha256"] != fingerprint:
        raise ValueError("output directory belongs to a different run")
    if not identity.exists():
        write_json(identity, dict(study=cfg["study"], sha256=fingerprint))
    methods_for_phase = list(cfg["methods"]) if phase == "test" else ["full", "li1", "li4", "safe", "strict1"]
    if all((bank_dir / f"{i:03}.jsonl.gz").exists() and
           all((live_dir / f"{i:03}-{m}.jsonl.gz").exists() for m in methods_for_phase) for i in groups):
        print(f"{phase} already complete", flush=True)
        return
    with Service(cfg, ROOT/".cache"/"service"/phase) as service, futures.ThreadPoolExecutor(cfg["slots"]) as pool, Monitor([p.pid for p in service.workers]) as monitor:
        # Use one development question, even when about to time a test block.
        warm = next(q for q in rows if q["split"] == "dev" and q["dataset"] == "arith")
        repeated = list(pool.map(lambda slot: service.generate(slot, warm, 0), range(cfg["slots"])))
        if any(signature(x) != signature(repeated[0]) for x in repeated):
            write_json(output / f"worker_mismatch_{phase}.json", repeated)
            raise RuntimeError("cross-worker reproducibility check failed")
        write_json(output / f"warm_{phase}.json", repeated)
        # Preserve only relevant device/build metadata for redistribution.
        log = (service.logdir / "worker-0.log").read_text(encoding="utf8", errors="replace")
        meta = [line for line in log.splitlines() if any(key in line for key in ("build: ", "ggml_vulkan: 0 =", "offloaded ", "model size", "model params", "n_ctx_per_seq"))]
        write_json(output / f"backend_{phase}.json", dict(worker_count=len(service.workers), lines=meta))
        began = time.monotonic()
        for block, items in groups.items():
            start = time.monotonic()
            bankfile = bank_dir / f"{block:03}.jsonl.gz"
            if not bankfile.exists():
                reference = run_block(service, pool, monitor, items, cfg["bank_k"], "full")
                write_lines(bankfile, reference["jobs"])
            bank = {(r["qid"], r["index"]):r for r in lines(bankfile)}
            assert len(bank) == len(items) * cfg["bank_k"]
            k = cfg["live_k"] if phase == "test" else 16
            methods = methods_for_phase.copy()
            random.Random(f"{cfg['seed_salt']}|{phase}|{block}").shuffle(methods)
            for order, method in enumerate(methods):
                target = live_dir / f"{block:03}-{method}.jsonl.gz"
                if target.exists(): continue
                r = run_block(service, pool, monitor, items, k, method)
                r.update(split=phase, block=block, order=order)
                diffs = [j for j in r["jobs"] if signature(j) != signature(bank[j["qid"], j["index"]])]
                if diffs:
                    j = min(diffs, key=lambda x:(x["index"], x["qid"]))
                    write_json(output / f"mismatch-{phase}-{block:03}-{method}.json",
                               dict(qid=j["qid"], index=j["index"], observed=j, reference=bank[j["qid"], j["index"]]))
                    write_lines(target.with_name("failed-"+target.name), [r])
                    raise RuntimeError("live trajectory mismatch; see retained witness")
                for qid, q in r["questions"].items():
                    tape = [bank[qid,i]["answer"] for i in range(k)]
                    strict_t, endpoint = first_stop(tape, "strict")
                    if (method != "asc" and q["winner"] != endpoint) or (method == "safe" and q["issued"] != strict_t):
                        write_json(output / f"endpoint-{phase}-{block:03}-{method}.json",
                                   dict(qid=qid, tape=tape, state=q, endpoint=endpoint, strict_t=strict_t))
                        write_lines(target.with_name("failed-"+target.name), [r])
                        raise RuntimeError("endpoint or zero-overshoot audit failed")
                write_lines(target, [r])
            print(f"{phase} block {block+1}/{len(groups)} complete ({time.monotonic()-start:.1f} s)", flush=True)
            if phase == "test" and time.monotonic() - began > 45*60:
                print("preregistered session limit reached", flush=True)
                break

@contextmanager
def exclusive_output(output):
    """Windows releases the advisory lock on exit, including a crashed owner."""
    import msvcrt
    lockdir = ROOT / ".cache" / "locks"
    lockdir.mkdir(parents=True, exist_ok=True)
    with (lockdir / (digest(str(output.resolve()).casefold()) + ".lock")).open("a+b") as f:
        if f.tell() == 0:
            f.write(b"0")
            f.flush()
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("another physical run owns this output directory") from exc
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=("dev","test"))
    p.add_argument("--config", type=Path, default=ROOT / "config/pilot-stable.json")
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    with exclusive_output(args.output):
        collect(args.phase, args.config, args.data, args.output)
