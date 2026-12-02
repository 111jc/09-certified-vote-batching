"""Pointwise uncertainty for latency tails, utilization, and paired accuracy differences."""
import math
import random
from collections import Counter
from .analysis import qtile
from .votes import INVALID

def tails(raw, summary, cfg):
    """Bootstrap two policies on the same independent workloads, retaining all tickets."""
    lookup={(r["split"],r["block"],r["policy"]):r for r in summary}
    ids=sorted(b for phase,b,m in raw if phase=="test" and m=="strict1")
    rng=random.Random(cfg["bootstrap_seed"])
    def flatten(method, field):
        result=[]
        for i,b in enumerate(ids):
            r=raw["test",b,method]
            values=([x["latency_s"] for x in r["jobs"]] if field=="request" else
                    [x["decision_s"] for x in r["questions"].values()])
            result.extend((1000*x,i) for x in values)
        return sorted(result)
    arrays={(m,f):flatten(m,f) for m in ("strict1","safe") for f in ("request","question")}
    def weighted_q95(arr,w):
        rank=math.ceil(.95*sum(w[i] for _,i in arr))
        count=0
        for value,i in arr:
            count+=w[i]
            if count>=rank:return value
        raise ValueError("empty bootstrap draw")
    def metrics(method,w):
        vals={f:weighted_q95(arrays[method,f],w) for f in ("request","question")}
        rr=[lookup["test",b,method] for b in ids]
        valid_s=sum(weight*r["gpu_sample_s"] for r,weight in zip(rr,w) if r["gpu_eligible"])
        vals["gpu"]=sum(weight*r["gpu_pct_s"] for r,weight in zip(rr,w) if r["gpu_eligible"])/valid_s if valid_s else None
        return vals
    orig={m:metrics(m,[1]*len(ids)) for m in ("strict1","safe")}
    deltas={key:[] for key in orig["safe"]}
    for _ in range(2000):
        sample=Counter(rng.choices(range(len(ids)),k=len(ids)))
        w=[sample[i] for i in range(len(ids))]
        left,right=metrics("strict1",w),metrics("safe",w)
        for key in deltas:
            if left[key] is not None and right[key] is not None:
                deltas[key].append(right[key]-left[key])
    records=[]
    for key,x in deltas.items():
        a,b=orig["strict1"][key],orig["safe"][key]
        records.append(dict(metric=key,units="percentage_points" if key=="gpu" else "ms",
                            strict1=a,safe=b,delta=b-a if a is not None and b is not None else None,
                            lo=qtile(x,.025) if x else None,hi=qtile(x,.975) if x else None,draws=len(x)))
    return records

def formats(bank,rows,ks):
    result=[]
    for k in ks:
        for ds in ("gsm","arith"):
            jobs=[j for qid,js in bank.items() if rows[qid]["dataset"]==ds and rows[qid]["split"]=="test" for j in js[:k]]
            if not jobs:continue
            invalid=[j for j in jobs if j["answer"]==INVALID]
            result.append(dict(dataset=ds,k=k,votes=len(jobs),invalid=len(invalid),
                               invalid_limit=sum(j["stop_type"]=="limit" for j in invalid),
                               invalid_eos=sum(j["stop_type"]=="eos" for j in invalid),
                               capped=sum(j["stop_type"]=="limit" for j in jobs),
                               min_tokens=min(j["tokens"] for j in jobs),p50_tokens=qtile([j["tokens"] for j in jobs],.5),
                               p95_tokens=qtile([j["tokens"] for j in jobs],.95),max_tokens=max(j["tokens"] for j in jobs)))
    return result
