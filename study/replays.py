"""Factorial sensitivity analyses. The clock in this module is a logical clock."""
from collections import defaultdict
from itertools import product
import random
from .analysis import summarize
from .scheduler import replay
from .live import result_questions

METHODS = ["full","strict1","fixed2","fixed4","fixed8","rr","li1","li4","li_safe","asc","safe"]

def run_one(qids, bank, gold, k, slots, method):
    plan,jobs,elapsed = replay(qids,bank,k,slots,method)
    return summarize(dict(k=k,policy=method,jobs=jobs,elapsed_s=elapsed,questions=result_questions(plan)),bank,gold)[0]

def empirical(bank, rows, cfg):
    groups=defaultdict(list)
    for qid,row in rows.items():
        if row["split"]=="test" and qid in bank:
            groups[row["block"]].append(qid)
    gold={q:r["gold"] for q,r in rows.items() if q in bank}
    workloads=[("mixed",i,qs) for i,qs in groups.items()]
    workloads.extend(("mixed_reversed",i,list(reversed(qs))) for i,qs in groups.items())
    workloads.extend(("single_"+rows[q]["dataset"],i,[q]) for i,qs in groups.items() for q in qs)
    ordered=[q for i in sorted(groups) for q in groups[i]]
    workloads.extend(("backlog8",i//8,ordered[i:i+8]) for i in range(0,len(ordered)-7,8))
    for (scenario,i,qs),k,s,m in product(workloads,cfg["replay_k"],cfg["replay_slots"],METHODS):
        yield dict(scenario=scenario,block=i,k=k,slots=s,policy=m,**run_one(qs,bank,gold,k,s,m))

def stress_bank(block, size, regime, timing, k=16):
    bank={}
    for q in range(size):
        rng=random.Random(f"cvb-stress-v1|{block}|{q}")
        labels=["1"]*k
        zeros={"unanimous":0,"high":k//16,"near":k//2-1,"tie":k//2}[regime]
        labels[:zeros]=["0"]*zeros
        rng.shuffle(labels)
        time_rng=random.Random(f"cvb-length-v1|{block}|{q}")
        durations=[1+(0.1*time_rng.random()) for _ in labels]
        if timing=="long":
            # Identical labels and base jitter as uniform; two traces cost 24 extra units.
            for i in time_rng.sample(range(k),2): durations[i]+=24
        bank[str(q)]=[dict(answer=x,tokens=1,latency_s=d) for x,d in zip(labels,durations)]
    return bank

def stresses():
    for block,n,regime,timing in product(range(24),(1,2,8),("unanimous","high","near","tie"),("uniform","long")):
        bank=stress_bank(block,n,regime,timing)
        for m in METHODS:
            yield dict(scenario=f"{regime}_{timing}_q{n}",block=block,k=16,slots=3,policy=m,
                       **run_one(list(bank),bank,{},16,3,m))
