"""Frozen question selection. The scheduler never sees gold, seeds of rivals, or future answers."""
import argparse
import re
from pathlib import Path
from .io_utils import ROOT, digest, lines, read_json, seed, write_json, write_lines

SYSTEM = "Solve the math word problem. Return only the final number on one line. Do not include units or an explanation."

def prompt(question):
    return f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n"

def synthetic(split, j, salt):
    qid = f"arith-{salt}-{split}-{j:03}"
    # Split-specific IDs select disjoint numeric ranges; templates recur by design.
    a = (3 if split == "dev" else 12) + seed(salt, qid, 0) % 9
    b = 2 + seed(salt, qid, 1) % 5
    c = 1 + seed(salt, qid, 2) % 6
    family = j % 4
    if family == 0:
        question = f"Each of {a} boxes holds {b} pens. Nina gives away {c} pens in total. How many pens are left?"
        program = ["sub", ["mul", a, b], c]
    elif family == 1:
        question = f"Jules has {a} red tiles and gets {b} blue tiles and {c} white tiles. How many tiles does Jules have now?"
        program = ["add", ["add", a, b], c]
    elif family == 2:
        question = f"There are {a*b} pears divided equally among {b} baskets. Then {c} pears are added to each basket. How many pears are in one basket now?"
        program = ["add", ["div", a*b, b], c]
    else:
        question = f"A ticket costs {b} dollars. Sam buys {a} tickets and pays a single booking fee of {c} dollars. How many dollars does Sam pay altogether?"
        program = ["add", ["mul", a, b], c]
    return dict(qid=qid, dataset="arith", question=question, gold=str(evaluate(program)), program=program, family=family)

def evaluate(expr):
    if isinstance(expr, int):
        return expr
    op, x, y = expr
    x, y = evaluate(x), evaluate(y)
    if op == "add": return x + y
    if op == "sub": return x - y
    if op == "mul": return x * y
    if op == "div" and y and x % y == 0: return x // y
    raise ValueError(expr)

def build(cfg, out):
    if cfg["questions_per_block"] != 2:
        raise ValueError("the mixed workload design requires one GSM and one arithmetic item per block")
    salt = cfg["seed_salt"]
    manifests = []
    excluded = set()
    prior_ids = set()
    if cfg["study"] == "expanded-v1":
        if out.resolve() == (ROOT / "data").resolve():
            raise ValueError("use a separate directory for the expanded study")
        prior = lines(ROOT / "data/questions.jsonl")
        excluded = {q["question"] for q in prior}
        prior_ids = {q["qid"] for q in prior}
    for split, upstream in (("dev", "train"), ("test", "test")):
        items = lines(ROOT / ".cache" / "gsm" / f"{upstream}.jsonl")
        # Keep integer-valued gold under our declared output alphabet; never filter by model output.
        indices = [i for i, x in enumerate(items) if re.fullmatch(r"-?\d+", x["answer"].rsplit("####", 1)[-1].strip().replace(",", ""))]
        indices = [i for i in indices if f"gsm-{upstream}-{i}" not in prior_ids and items[i]["question"] not in excluded]
        indices.sort(key=lambda i: digest(f"{salt}|gsm|{upstream}|{i}"))
        seen = set(excluded)
        for block in range(cfg[f"{split}_blocks"]):
            i = indices[block]
            item = items[i]
            gsm = dict(qid=f"gsm-{upstream}-{i}", dataset="gsm", question=item["question"],
                       gold=str(int(item["answer"].rsplit("####", 1)[1].strip().replace(",", ""))), source_row=i)
            j = block
            arith = synthetic(split, j, salt)
            while arith["question"] in seen:
                j += cfg[f"{split}_blocks"]
                arith = synthetic(split, j, salt)
            seen.add(arith["question"])
            for row in (gsm, arith):
                qid = row["qid"]
                manifests.append(dict(**row, split=split, block=block, prompt_sha256=digest(prompt(row["question"])),
                                      seeds=[seed(salt, qid, k) for k in range(cfg["bank_k"])]))
    assert len({r["qid"] for r in manifests}) == len(manifests)
    assert len({r["question"] for r in manifests}) == len(manifests)
    write_lines(out / "questions.jsonl", manifests)
    write_json(out / "split_hashes.json", {s: digest("\n".join(r["qid"] for r in manifests if r["split"] == s)) for s in ("dev", "test")})

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path, default=ROOT / "config/pilot.json")
    p.add_argument("--out", type=Path, default=ROOT / "data")
    args = p.parse_args()
    build(read_json(args.config), args.out)
