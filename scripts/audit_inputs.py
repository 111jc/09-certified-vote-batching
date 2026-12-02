"""Rebuild both split lists from the checksum-pinned official GSM8K files."""
import argparse
import hashlib
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from fetch import run as fetch
from study.dataset import build, evaluate
from study.io_utils import lines, read_json, write_json

def check(fetch_inputs=False):
    if fetch_inputs:fetch("gsm")
    actual={}
    for name,wanted in read_json(ROOT/"data/upstream.json").items():
        with (ROOT/".cache/gsm"/name).open("rb") as f:
            actual[name]=hashlib.file_digest(f,"sha256").hexdigest()
        assert actual[name]==wanted
    source={s:lines(ROOT/".cache/gsm"/f"{s}.jsonl") for s in ("train","test")}
    records=[]
    with tempfile.TemporaryDirectory(dir=ROOT/".cache",prefix="inputs-") as tmp:
        for config,folder in (("pilot-stable.json",ROOT/"data"),("expanded.json",ROOT/"data/expanded")):
            cfg=read_json(ROOT/"config"/config)
            target=Path(tmp)/cfg["study"]
            build(cfg,target)
            for name in ("questions.jsonl","split_hashes.json"):
                assert (target/name).read_bytes()==(folder/name).read_bytes()
            for r in lines(target/"questions.jsonl"):
                if r["dataset"]=="gsm":
                    upstream="train" if r["split"]=="dev" else "test"
                    original=source[upstream][r["source_row"]]
                    assert original["question"]==r["question"]
                    assert str(int(original["answer"].rsplit("####",1)[1].strip().replace(",","")))==r["gold"]
                else:
                    assert str(evaluate(r["program"]))==r["gold"]
                records.append(r)
    assert len({r["question"] for r in records})==len(records)
    assert len({r["qid"] for r in records})==len(records)
    return dict(upstream_sha256=actual,question_count=len(records),
                checked_gsm_rows=sum(r["dataset"]=="gsm" for r in records),
                executed_programs=sum(r["dataset"]=="arith" for r in records),
                regenerated_splits=["pilot/dev","pilot/test","expanded/dev","expanded/test"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--log",type=Path)
    args=p.parse_args()
    result=check(args.fetch)
    if args.log:write_json(args.log,result)
    print(result)
