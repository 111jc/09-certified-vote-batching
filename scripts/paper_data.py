"""Build the common numerical source for both IEEE editions from the raw jobs."""
import argparse
import csv
import gzip
import json
import math
import random
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ("full","strict1","fixed4","rr","li1","li4","li_safe","asc","safe")
METHOD = {m: name for m,name in zip(POLICIES,("Full","Strict","Fixed","Round","LiOne","LiFour","LiWave","Asc","Safe"))}

def jobs(path):
    with gzip.open(path,"rt",encoding="utf8") as f:
        return [json.loads(line) for line in f]

def csv_rows(path):
    with path.open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f))

def confidence(ref, alt, seed):
    n=len(ref)
    rng=random.Random(seed)
    differences, percentages=[],[]
    for _ in range(10000):
        ii=rng.choices(range(n),k=n)
        a=sum(ref[i] for i in ii)
        b=sum(alt[i] for i in ii)
        differences.append((a-b)/n)
        percentages.append(100*(1-b/a))
    def interval(values):
        values.sort()
        return [values[math.ceil(len(values)*p)-1] for p in (.025,.975)]
    return (mean(ref),mean(alt),mean(ref)-mean(alt),100*(1-sum(alt)/sum(ref)),
            *interval(differences),*interval(percentages))

def save(path,txt):
    path.write_text(txt.rstrip()+"\n",encoding="utf8",newline="\n")

def write_table(path,macro,rows):
    body="\n".join(" & ".join(row)+r" \\" for row in rows)
    save(path,"\\newcommand{\\"+macro+"}{%\n"+body+"%\n}")

def inside(x,a,b):
    places=4 if any(0 < abs(v) < .0005 for v in (a,b)) else 3
    return f"{x:.{places}f} [{a:.{places}f}, {b:.{places}f}]"

def endpoints(source):
    votes=Counter(source)
    order=lambda x:(x=="<invalid>",0 if x=="<invalid>" else int(x))
    full=min(votes,key=lambda x:(-votes[x],order(x)))
    partial=Counter()
    for i,x in enumerate(source,1):
        partial[x]+=1
        ranked=sorted(partial.values(),reverse=True)+[0]
        if ranked[0]-ranked[1]>len(source)-i:
            return full,i
    return full,len(source)

def generate(out, results_root=ROOT/"results"):
    out.mkdir(exist_ok=True,parents=True)
    panel_rows, cost_rows, quality_rows, fig = [],[],[],[]
    for k, panel, seed, n, q, res in [
            (8,"pilot-stable",9021202,16,2,results_root),
            (16,"expanded",19021202,64,2,results_root/"expanded"),
            (8,"backlog8",9080312,4,8,results_root)]:
        backlog=q==8
        folder=ROOT/"logs"/panel if backlog else ROOT/"logs"/panel/"live/test"
        methods=("strict1","li_safe","safe") if backlog else POLICIES
        blocks={m:[jobs(folder/f"{i:03}-{m}.jsonl.gz")[0] for i in range(n)] for m in methods}
        elapsed=lambda m:[r["elapsed_s"] for r in blocks[m]]
        targets=csv_rows(res/("backlog_physical_comparisons.csv" if backlog else "physical_comparisons.csv"))
        targets={r["baseline"]:r for r in targets if r.get("split","test")=="test"}
        totals={}
        for m in methods:
            alljobs=[j for r in blocks[m] for j in r["jobs"]]
            totals[m]=(len(alljobs),sum(j["tokens"] for j in alljobs))
            if m=="safe":continue
            c=confidence(elapsed(m),elapsed("safe"),seed)
            keys=("base","proposed","delta","pct","delta_lo","delta_hi","pct_lo","pct_hi")
            assert all(math.isclose(x,float(targets[m][key]),abs_tol=1e-10) for x,key in zip(c,keys))
            if m=="strict1":
                base,other,d,p,dl,dh,pl,ph=c
                panel_rows.append([str(k),str(q),str(n),f"{base:.3f}",f"{other:.3f}",
                                   inside(d,dl,dh),f"{p:.2f} [{pl:.2f}, {ph:.2f}]",str(totals[m][0]),str(totals[m][1])])
                rep=next(r for r in csv_rows(res/"replay_comparisons.csv")
                         if (r["scenario"],int(r["k"]),int(r["slots"]))==("backlog8" if backlog else "mixed",k,3))
                fig.append([3-len(fig),p,p-pl,ph-p,float(rep["pct"]),float(rep["pct"])-float(rep["pct_lo"]),float(rep["pct_hi"])-float(rep["pct"])])
        assert totals["safe"]==totals["strict1"]
        if not backlog:
            manifest=ROOT/("data/expanded/questions.jsonl" if k==16 else "data/questions.jsonl")
            qmap={x["qid"]:x for x in map(json.loads,manifest.read_text(encoding="utf8").splitlines())}
            sums={ds:Counter() for ds in ("gsm","arith")}
            for i in range(n):
                bank=jobs(ROOT/"logs"/panel/"bank/test"/f"{i:03}.jsonl.gz")
                for qid,decision in blocks["safe"][i]["questions"].items():
                    tape=[j for j in sorted(bank,key=lambda j:j["index"]) if j["qid"]==qid][:k]
                    w,t=endpoints([j["answer"] for j in tape])
                    assert w==decision["winner"] and t==decision["issued"]
                    s=sums[qmap[qid]["dataset"]]
                    correct=w==qmap[qid]["gold"]
                    s.update(dict(n=1,correct=int(correct),early_right=int(t<k and correct),
                                  early_wrong=int(t<k and not correct),cap=int(t==k),invalid=int(w=="<invalid>")))
            for ds,s in sums.items():
                quality_rows.append([str(k),r"\Gsm" if ds=="gsm" else r"\Arith",f"{s['correct']}/{s['n']}",
                                     str(s["early_right"]),str(s["early_wrong"]),str(s["cap"]),str(s["invalid"])])
        if k==16:
            summary={r["policy"]:r for r in csv_rows(res/"physical_summary.csv") if r["split"]=="test"}
            for m in methods:
                delta=float(targets[m]["delta"]) if m!="safe" else 0.
                f=targets.get(m)
                rel=(f"{float(f['pct']):.2f} [{float(f['pct_lo']):.2f}, {float(f['pct_hi']):.2f}]" if f else r"\textemdash")
                s=summary[m]
                cost_rows.append([r"\M"+METHOD[m],f"{mean(elapsed(m)):.3f}",f"{delta:.3f}",rel,
                                  str(totals[m][0]),str(totals[m][1]),f"{float(s['p95_ms']):.0f}",f"{float(s['gpupct']):.1f}"])
    write_table(out/"panels.tex","PanelData",panel_rows)
    write_table(out/"baselines.tex","BaselineData",cost_rows)
    write_table(out/"quality.tex","QualityData",quality_rows)
    with (out/"forest.csv").open("w",newline="",encoding="utf8") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["row","physical","plo","phi","replay","rlo","rhi"])
        w.writerows(fig)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=ROOT/"paper/generated")
    generate(p.parse_args().out)
