"""Exploratory physical queue-saturation ablation on all 32 held-out pilot questions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import random
from .analysis import bank_map, csv_file, paired, summarize
from .audit import audit_live
from .gpu import Monitor
from .io_utils import ROOT, lines, read_json, write_json, write_lines
from .live import exclusive_output, run_block, signature
from .service import Service

def inputs():
    cfg=read_json(ROOT/"config/pilot-stable.json")
    design=read_json(ROOT/"config/backlog-ablation.json")
    rows=lines(ROOT/"data/questions.jsonl")
    bank={}
    for f in sorted((ROOT/"logs/pilot-stable/bank/test").glob("*.gz")):
        bank.update(bank_map(lines(f)))
    return cfg,design,rows,bank

def members(rows,block_ids):
    return {q["qid"]:q for q in rows if q["split"]=="test" and q["block"] in block_ids}

def collect(output):
    cfg,design,rows,bank=inputs()
    output.mkdir(parents=True,exist_ok=True)
    with exclusive_output(output), Service(cfg,ROOT/".cache/service/backlog") as service, ThreadPoolExecutor(cfg["slots"]) as pool, Monitor([w.pid for w in service.workers]) as monitor:
        q=next(x for x in rows if x["split"]=="dev" and x["dataset"]=="arith")
        warm=list(pool.map(lambda slot: service.generate(slot,q,0),range(cfg["slots"])))
        assert all(signature(x)==signature(warm[0]) for x in warm)
        write_json(output/"warm.json",warm)
        for block,ids in enumerate(design["ordered_block_groups"]):
            items=members(rows,ids)
            assert len(items)==design["questions_per_block"]
            methods=design["methods"].copy()
            random.Random(f"{design['order_seed']}|{block}").shuffle(methods)
            for order,method in enumerate(methods):
                path=output/f"{block:03}-{method}.jsonl.gz"
                if path.exists():continue
                r=run_block(service,pool,monitor,items,design["k"],method)
                r.update(split="test",block=block,order=order)
                bad=[j for j in r["jobs"] if signature(j)!=signature(bank[j["qid"]][j["index"]])]
                if bad:
                    first=min(bad,key=lambda j:(j["index"],j["qid"]))
                    write_json(output/"mismatch.json",dict(observed=first,reference=bank[first["qid"]][first["index"]]))
                    write_lines(output/("failed-"+path.name),[r])
                    raise RuntimeError("backlog ablation trajectory mismatch")
                audit_live(r,{qid:bank[qid] for qid in items})
                write_lines(path,[r])
            print(f"exploratory backlog block {block+1}/4 complete",flush=True)

def analyze(source,out):
    _,d,rows,bank=inputs()
    records=[]
    for i,ids in enumerate(d["ordered_block_groups"]):
        paths=[source/f"{i:03}-{m}.jsonl.gz" for m in d["methods"]]
        if not all(p.is_file() for p in paths):continue
        items=members(rows,ids)
        sub={qid:bank[qid] for qid in items}
        for m,p in zip(d["methods"],paths):
            r,=lines(p)
            assert (r["policy"],r["k"],r["slots"],r["block"])==(m,d["k"],d["slots"],i)
            audit_live(r,sub)
            s,_=summarize(r,sub,{q:v["gold"] for q,v in items.items()})
            records.append(dict(block=i,policy=m,**s))
    if not records:return None
    by={m:[r for r in records if r["policy"]==m] for m in d["methods"]}
    stats=[]
    safe=by["safe"]
    for m in ("strict1","li_safe"):
        b=by[m]
        x=paired([r["elapsed_s"] for r in b],[r["elapsed_s"] for r in safe],d["bootstrap_draws"],d["bootstrap_seed"])
        stats.append(dict(baseline=m,**x,base_tickets=sum(r["requests"] for r in b),safe_tickets=sum(r["requests"] for r in safe),
                          base_tokens=sum(r["tokens"] for r in b),safe_tokens=sum(r["tokens"] for r in safe)))
    csv_file(out/"backlog_physical_blocks.csv",records)
    csv_file(out/"backlog_physical_comparisons.csv",stats)
    x=stats[0]
    return (f"小试结束后，用全部 32 道小试测试题做了探索性积压实验。每四个原块合成一个八题批次，"
            f"完成 {x['n']}/4 个三槽实机块，仍使用 K=8。严格逐票平均 {x['base']:.3f} 秒，安全批量 {x['proposed']:.3f} 秒。"
            f"按逐票减安全批量计算，差值 {x['delta']:.4f} 秒，95% 区间 [{x['delta_lo']:.4f}, {x['delta_hi']:.4f}]，"
            f"相对节省 {x['pct']:.2f}%，区间 [{x['pct_lo']:.2f}, {x['pct_hi']:.2f}]%。"
            f"两法各发 {x['safe_tickets']} 票。四块区间只描述这组负载，复用的题目不计为新样本。"
            " [实机积压消融与强对照](results/backlog_physical_comparisons.csv)")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    collect(parser.parse_args().output)
