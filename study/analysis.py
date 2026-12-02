"""Analysis shared by the physical and discrete-event experiments; time bases stay distinct."""
from collections import Counter, defaultdict
import csv
import math
import random
from statistics import mean
from .scheduler import rule_for
from .votes import INVALID, first_stop

def winner(answers):
    """Independent reference: select the smallest integer among all maximal counts."""
    counts = Counter(answers)
    maximum = max(counts.values())
    tied_numbers = [int(a) for a, n in counts.items() if n == maximum and a != INVALID]
    return str(min(tied_numbers)) if tied_numbers else INVALID

def qtile(xs, p):
    return sorted(xs)[max(0, math.ceil(p*len(xs))-1)]

def bank_map(jobs):
    result = defaultdict(list)
    for j in sorted(jobs, key=lambda x:(x["qid"],x["index"])):
        assert j["index"] == len(result[j["qid"]])
        result[j["qid"]].append(j)
    return dict(result)

def audit_cost(answers, method):
    t, _ = first_stop(answers, "strict")
    own = len(answers) if method=="full" else first_stop(answers,rule_for(method))[0]
    return t, own

def summarize(r, bank, gold):
    jobs, qs, k, m = r["jobs"], r["questions"], r["k"], r["policy"]
    details = []
    for qid,q in qs.items():
        tape = [j["answer"] for j in bank[qid][:k]]
        endpoint = winner(tape)
        strict_t, own = audit_cost(tape,m)
        details.append(dict(qid=qid, **q, reference=endpoint,gold=gold.get(qid),
                            correct=(q["winner"]==gold[qid]) if qid in gold else None,
                            agree=(q["winner"]==endpoint), strictly_needed=strict_t,own_needed=own))
    gpu = r.get("gpu", [])
    valid = [x for x in gpu if x["engines"]]
    coverage = sum(x["end_s"]-x["start_s"] for x in valid)
    gpu_integral = sum((x["end_s"]-x["start_s"])*max(x["engines"].values()) for x in valid)
    return dict(elapsed_s=r["elapsed_s"], requests=len(jobs), tokens=sum(j["tokens"] for j in jobs),
                qcount=len(qs), correct=sum(x["correct"] for x in details) if gold else None,
                agree=sum(x["agree"] for x in details), strict_over=sum(max(0,x["issued"]-x["strictly_needed"]) for x in details),
                strict_delta=sum(x["issued"]-x["strictly_needed"] for x in details),
                own_over=sum(x["issued"]-x["own_needed"] for x in details),
                request_p95_s=qtile([j["latency_s"] for j in jobs],.95),
                question_p95_s=qtile([q["decision_s"] for q in qs.values()],.95),
                gpu_sample_s=coverage,gpu_pct_s=gpu_integral,gpu_eligible=coverage>=.5*r["elapsed_s"]),details

def paired(a, b, draws, seed):
    """a = baseline, b = proposed. All index draws are paired entire independent blocks."""
    if not a or len(a)!=len(b): raise ValueError("unpaired data")
    rng = random.Random(seed)
    n = len(a)
    diffs, rates = [], []
    for _ in range(draws):
        ix = rng.choices(range(n), k=n)
        x,y = sum(a[i] for i in ix),sum(b[i] for i in ix)
        diffs.append((x-y)/n)
        rates.append(100*(1-y/x))
    return dict(base=mean(a), proposed=mean(b), delta=mean(a)-mean(b), pct=100*(1-sum(b)/sum(a)),
                delta_lo=qtile(diffs,.025),delta_hi=qtile(diffs,.975),
                pct_lo=qtile(rates,.025),pct_hi=qtile(rates,.975),n=n)

def csv_file(path, rows):
    if not rows: raise ValueError(f"empty table: {path}")
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("w",encoding="utf8",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
