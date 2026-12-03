"""Run a development-only GPU integrity check. Fresh timings do not enter the paper."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from study.analysis import bank_map
from study.audit import audit_live
from study.gpu import Monitor
from study.io_utils import lines, read_json, write_lines
from study.live import run_block, signature
from study.service import Service

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    cfg = read_json(ROOT / "config/pilot-stable.json")
    items = {r["qid"]: r for r in lines(ROOT / "data/questions.jsonl")
             if r["split"] == "dev" and r["block"] == 0}
    bank = bank_map(lines(ROOT / "logs/pilot-stable/bank/dev/000.jsonl.gz"))
    warm = next(q for q in items.values() if q["dataset"] == "arith")
    with Service(cfg, ROOT / ".cache/final-smoke-workers") as svc, ThreadPoolExecutor(cfg["slots"]) as pool, Monitor([p.pid for p in svc.workers]) as gpu:
        probes = list(pool.map(lambda slot: svc.generate(slot, warm, 0), range(cfg["slots"])))
        assert all(signature(p) == signature(probes[0]) for p in probes)
        for method in ("full", "strict1", "safe", "fixed4", "li1", "li_safe", "asc"):
            result = run_block(svc, pool, gpu, items, 16, method)
            result.update(split="dev", block=0)
            write_lines(out / f"{method}.jsonl.gz", [result])
            audit_live(result, bank)
            print(method, len(result["jobs"]), "tickets matched", flush=True)

if __name__ == "__main__":
    main()
