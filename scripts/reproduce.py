"""Offline, one-command release verification; no model download or GPU required."""
import argparse
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from checksums import verify_manifest
from tables import build
from paper_data import generate as generate_ieee_data
from study.dataset import evaluate, prompt
from study.examples import examples
from study.io_utils import digest, lines, read_json, seed
from study.votes import normalize

def check_splits():
    panels=[]
    for cfg_path,directory in (("pilot-stable.json",ROOT/"data"),("expanded.json",ROOT/"data/expanded")):
        cfg=read_json(ROOT/"config"/cfg_path)
        questions=lines(directory/"questions.jsonl")
        byid={q["qid"]:q for q in questions}
        assert len(byid)==len(questions)==2*(cfg["dev_blocks"]+cfg["test_blocks"])
        assert len({q["question"] for q in questions})==len(questions)
        hashes=read_json(directory/"split_hashes.json")
        for phase in ("dev","test"):
            split=[q for q in questions if q["split"]==phase]
            assert hashes[phase]==digest("\n".join(q["qid"] for q in split))
            assert len(split)==2*cfg[phase+"_blocks"]
            for i in range(cfg[phase+"_blocks"]):
                assert [r["dataset"] for r in split if r["block"]==i]==["gsm","arith"]
        for q in questions:
            assert digest(prompt(q["question"]))==q["prompt_sha256"]
            assert q["seeds"]==[seed(cfg["seed_salt"],q["qid"],i) for i in range(cfg["bank_k"])]
            if q["dataset"]=="arith":
                assert str(evaluate(q["program"]))==q["gold"]
            else:
                upstream="train" if q["split"]=="dev" else "test"
                assert q["qid"]==f"gsm-{upstream}-{q['source_row']}"
        panels.append(({q["question"] for q in questions},set(byid)))
    assert not panels[0][0]&panels[1][0] and not panels[0][1]&panels[1][1]

def compare_files(tmp):
    files=[p.relative_to(ROOT) for p in (ROOT/"results").rglob("*") if p.is_file()]
    files.extend([Path("PAPER.md"),Path("paper/CONFIRMATION.md")])
    files.extend(p.relative_to(ROOT) for p in (ROOT/"paper/generated").iterdir() if p.is_file())
    if {p.relative_to(tmp) for p in (tmp/"results").rglob("*") if p.is_file()}!={p for p in files if p.parts[0]=="results"}:
        raise ValueError("result table inventory changed")
    for name in files:
        a,b=ROOT/name,tmp/name
        if not b.is_file():
            raise ValueError(f"missing rebuilt file: {name}")
        before,after=a.read_bytes(),b.read_bytes()
        if name.suffix==".gz":
            before,after=gzip.decompress(before),gzip.decompress(after)
        if before!=after:
            raise ValueError(f"rebuilt output differs: {name}")
    return len(files)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--lean",action="store_true",help="also rerun lake build and the axiom audit")
    args=parser.parse_args()
    if not __debug__:raise SystemExit("run Python without -O to enable the audit assertions")
    print(f"SHA-256 verified for {verify_manifest()} files.",flush=True)
    check_splits()
    assert examples()==read_json(ROOT/"logs/counterexamples.json")
    witness=read_json(ROOT/"logs/pilot/mismatch-dev-000-li4.json")
    reference,observed=witness["reference"],witness["observed"]
    assert all(reference[k]==observed[k] for k in ("qid","index","seed","slot"))
    assert reference["token_ids"][:1]==observed["token_ids"][:1] and reference["token_ids"][1]!=observed["token_ids"][1]
    assert normalize(reference["raw"])==normalize(observed["raw"])=="<invalid>"
    suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"))
    if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
        raise SystemExit(1)
    cache=ROOT/".cache"
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="verify-",dir=cache) as tmp:
        tmp=Path(tmp)
        if args.lean:
            subprocess.run([sys.executable,str(ROOT/"scripts/proof.py"),"--log",str(tmp/"lean-build.txt")],cwd=ROOT,check=True)
        build(tmp)
        generate_ieee_data(tmp/"paper/generated",tmp/"results")
        print(f"Matched {compare_files(tmp)} rebuilt papers and result files byte for byte (JSONL after decompression).",flush=True)

if __name__=="__main__":main()
