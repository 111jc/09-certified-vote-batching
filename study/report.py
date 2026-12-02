"""Rebuild all reported measurements directly from the immutable per-ticket logs."""
import argparse
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from .analysis import csv_file, paired, qtile, summarize, winner
from .audit import audit_bank, audit_live
from .io_utils import ROOT, digest, lines, read_json, write_json, write_lines
from .replays import empirical, stresses
from .secondary import formats, tails
from .votes import INVALID, first_stop

LABEL={"full":"完整 K 票","strict1":"严格逐票","fixed2":"固定 2 票","fixed4":"固定 4 票","fixed8":"固定 8 票",
       "rr":"逐题轮转、在途排空","li1":"Li 证书逐票","li4":"Li 证书 4 票","li_safe":"Li 证书安全批量",
       "asc":"ASC β(.95)","safe":"本文严格安全批量"}
DATASET={"gsm":"GSM8K","arith":"自建算术"}

def wilson(x,n):
    z=1.959963984540054
    p=x/n
    d=1+z*z/n
    s=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))
    return (100*(p+z*z/(2*n)-s)/d,100*(p+z*z/(2*n)+s)/d)

def audit_input(source,rows,cfg):
    raw,per_question,summary,bank={},[],[],{}
    audit=dict(reference_votes=0,measured_votes=0,out_of_order_reference=0,out_of_order_timed=0,
               complete_blocks={},incomplete_blocks={},expected_blocks={},
               failure_witnesses=sorted(p.name for p in source.glob("*mismatch*.json")))
    for phase in ("dev","test"):
        paths=sorted((source/"bank"/phase).glob("*.jsonl.gz"))
        methods=cfg["methods"] if phase=="test" else ["full","li1","li4","safe","strict1"]
        done=[]
        partial=[]
        for path in paths:
            block=int(path.name.split(".")[0])
            members={qid:q for qid,q in rows.items() if q["block"]==block and q["split"]==phase}
            jobs=lines(path)
            sub,inv=audit_bank(jobs,members,cfg)
            bank.update(sub)
            audit["reference_votes"]+=len(jobs)
            audit["out_of_order_reference"]+=inv
            files=[source/"live"/phase/f"{block:03}-{m}.jsonl.gz" for m in methods]
            if not all(p.is_file() for p in files):
                partial.append(block)
                continue
            done.append(block)
            for m,live in zip(methods,files):
                r,=lines(live)
                assert (r["policy"],r["block"],r["split"],r["slots"],r["k"])==(m,block,phase,cfg["slots"],cfg["live_k"] if phase=="test" else 16)
                audit["out_of_order_timed"]+=audit_live(r,sub)
                audit["measured_votes"]+=len(r["jobs"])
                raw[phase,block,m]=r
                metrics,qs=summarize(r,sub,{q:v["gold"] for q,v in members.items()})
                summary.append(dict(split=phase,block=block,policy=m,k=r["k"],order=r["order"],slots=r["slots"],**metrics))
                for q in qs:
                    per_question.append(dict(split=phase,block=block,k=r["k"],policy=m,dataset=rows[q["qid"]]["dataset"],**q))
        audit["complete_blocks"][phase]=done
        audit["incomplete_blocks"][phase]=partial
        audit["expected_blocks"][phase]=cfg[phase+"_blocks"]
    return raw,per_question,summary,bank,audit

def aggregate(raw,summary):
    by=defaultdict(list)
    for r in summary: by[r["split"],r["policy"]].append(r)
    records=[]
    for (phase,m),rr in by.items():
        blocks=[raw[phase,x["block"],m] for x in rr]
        covered=[x for x in rr if x["gpu_eligible"]]
        gpu_s=sum(x["gpu_sample_s"] for x in covered)
        all_s=sum(x["elapsed_s"] for x in rr)
        records.append(dict(split=phase,policy=m,n=len(rr),wall=mean(x["elapsed_s"] for x in rr),
                            requests=mean(x["requests"] for x in rr),tokens=mean(x["tokens"] for x in rr),
                            tickets=sum(x["requests"] for x in rr),token_total=sum(x["tokens"] for x in rr),
                            p95_ms=1000*qtile([j["latency_s"] for r in blocks for j in r["jobs"]],.95),
                            q95_ms=1000*qtile([q["decision_s"] for r in blocks for q in r["questions"].values()],.95),
                            gpupct=sum(x["gpu_pct_s"] for x in covered)/gpu_s if gpu_s else None,
                            coverage_pct=100*gpu_s/all_s,covered_blocks=len(covered),
                            correct=sum(x["correct"] for x in rr),agreement=sum(x["agree"] for x in rr),
                            nq=sum(x["qcount"] for x in rr),strict_over=sum(x["strict_over"] for x in rr),
                            own_over=sum(x["own_over"] for x in rr),strict_delta=sum(x["strict_delta"] for x in rr)))
    return records

def experiment_cost(raw, bank, items):
    phases={}
    for phase in ("dev","test"):
        reference=[j for qid,js in bank.items() if items[qid]["split"]==phase for j in js]
        timed=[r for (s,_,_),r in raw.items() if s==phase]
        phases[phase]=dict(reference_tickets=len(reference),reference_tokens=sum(j["tokens"] for j in reference),
                           timed_tickets=sum(len(r["jobs"]) for r in timed),
                           timed_tokens=sum(j["tokens"] for r in timed for j in r["jobs"]),
                           summed_timed_wall_s=sum(r["elapsed_s"] for r in timed))
    return phases

def comparisons(summary,cfg):
    result=[]
    for phase in ("dev","test"):
        by=defaultdict(dict)
        for r in summary:
            if r["split"]==phase: by[r["policy"]][r["block"]]=r
        for m,records in by.items():
            if m=="safe":continue
            ids=sorted(records.keys() & by["safe"].keys())
            base=[records[i] for i in ids]
            safe=[by["safe"][i] for i in ids]
            result.append(dict(split=phase,baseline=m,**paired([x["elapsed_s"] for x in base],
                               [x["elapsed_s"] for x in safe],cfg["bootstrap_draws"],cfg["bootstrap_seed"]),
                               base_tickets=mean(x["requests"] for x in base),safe_tickets=mean(x["requests"] for x in safe),
                               base_tokens=mean(x["tokens"] for x in base),safe_tokens=mean(x["tokens"] for x in safe)))
    return result

def quality(bank,rows,cfg):
    result=[]
    for k in cfg["replay_k"]:
        for ds in ("gsm","arith"):
            pp=[(q,bank[q][:k]) for q,r in rows.items() if q in bank and r["split"]=="test" and r["dataset"]==ds]
            if not pp: continue
            for rule in ("strict","li","asc"):
                good=early_good=early_bad=early_invalid=agree=invalid_votes=invalid_endpoints=0
                for q,js in pp:
                    answers=[x["answer"] for x in js]
                    t,w=first_stop(answers,rule)
                    correct=w==rows[q]["gold"]
                    good+=correct
                    agree+=w==winner(answers)
                    early_good+=t<k and correct
                    early_bad+=t<k and not correct
                    early_invalid+=t<k and w==INVALID
                    invalid_endpoints+=w==INVALID
                    invalid_votes+=answers.count(INVALID)
                n=len(pp)
                lo,hi=wilson(good,n)
                result.append(dict(k=k,dataset=ds,rule=rule,n=n,agree=agree,correct=good,
                                   accuracy_pct=100*good/n,wilson_lo=lo,wilson_hi=hi,early_correct=early_good,
                                   early_wrong=early_bad,early_invalid=early_invalid,at_cap=n-early_good-early_bad,
                                   invalid_winners=invalid_endpoints,invalid_votes=invalid_votes,votes=n*k))
    return result

def pattern_comparisons(records,draws,seed):
    groups=defaultdict(lambda: defaultdict(dict))
    for row in records:
        groups[row["scenario"],row["k"],row["slots"]][row["policy"]][row["block"]]=row
    out=[]
    for (scenario,k,s),methods in groups.items():
        base,proposed=methods["strict1"],methods["safe"]
        ix=sorted(base)
        x=[base[i] for i in ix]
        y=[proposed[i] for i in ix]
        assert all(a["requests"]==b["requests"] and a["tokens"]==b["tokens"] for a,b in zip(x,y))
        assert all(r["agree"]==r["qcount"] for rows in methods.values() for r in rows.values() if r["policy"]!="asc")
        assert all(r["own_over"]==0 for r in methods["li_safe"].values())
        stats=paired([r["elapsed_s"] for r in x],[r["elapsed_s"] for r in y],draws,seed)
        out.append(dict(scenario=scenario,k=k,slots=s,**stats,requests=mean(r["requests"] for r in y),
                        tokens=mean(r["tokens"] for r in y),base_faster=sum(a["elapsed_s"]+1e-9<b["elapsed_s"] for a,b in zip(x,y))))
    return out

def shorten_switch(tape):
    # Preserve temporal order. With K<=8 here, search all subsequences shortest-first.
    from itertools import combinations
    for k in range(1,len(tape)+1):
        for ix in combinations(range(len(tape)),k):
            xs=[tape[i] for i in ix]
            t,w=first_stop(xs,"asc")
            if w!=winner(xs):return dict(tape=xs,retained_indices=ix,asc_prefix=t,asc=w,full=winner(xs))

def format_ci(x,y,d=1):
    def bound(v):
        if abs(v)<1e-10:
            return f"{0:.{d}f}"
        places=d
        while round(v,places)==0 and places<6:
            places+=1
        return f"{v:.{places}f}"
    return f"[{bound(x)}, {bound(y)}]"

def scenario_label(name):
    if name=="mixed": return "两题混合"
    if name=="backlog8": return "八题积压"
    regime,timing,size=name.split("_")
    margin={"unanimous":"16∶0","high":"15∶1","near":"9∶7","tie":"8∶8"}[regime]
    durations="长度接近" if timing=="uniform" else "含长任务"
    return f"{size[1:]}题 · {margin} · {durations}"

def ablation_table(sims, cfg):
    methods=defaultdict(dict)
    for r in sims:
        if (r["scenario"],r["k"],r["slots"])==("mixed",16,3):
            methods[r["policy"]][r["block"]]=r
    rows=[]
    for m in ("strict1","fixed2","fixed4","fixed8","li1","li_safe"):
        base=[methods[m][i] for i in sorted(methods[m])]
        proposed=[methods["safe"][a["block"]] for a in base]
        result=paired([a["elapsed_s"] for a in base],[a["elapsed_s"] for a in proposed],2000,cfg["bootstrap_seed"])
        rows.append(dict(baseline=m,**result,base_tickets=mean(a["requests"] for a in base),
                         safe_tickets=mean(a["requests"] for a in proposed),base_tokens=mean(a["tokens"] for a in base),
                         safe_tokens=mean(a["tokens"] for a in proposed)))
    return rows

def render_paper(cfg,agg,cmps,qual,sim,stress,ablations,audit,tail,form,confirmation,backlog_note):
    table={}
    test={x["policy"]:x for x in agg if x["split"]=="test"}
    main=next(x for x in cmps if x["split"]=="test" and x["baseline"]=="strict1")
    if main["pct_lo"]>5: verdict="区间下限超过预定的 5%，达到本配置的有意义加速标准。"
    elif main["pct_hi"] < -5: verdict="区间上限仍低于 −5%，本配置出现有意义的退化。"
    elif main["pct_lo"]>=-5 and main["pct_hi"]<=5: verdict="整个区间落在 ±5% 内，满足预定等效标准。"
    elif main["pct_lo"]>0: verdict="差异方向为正，区间仍与 5% 阈值相交，有意义加速的证据不足。"
    elif main["pct_hi"]<0: verdict="差异方向为负，有意义退化的幅度仍不确定。"
    else: verdict="区间包含零，证据不足以判定有意义的加速或等效。"
    table["MAIN"]=(f"在 {main['n']} 个独立测试工作负载中，严格逐票平均 {main['base']:.3f} 秒，安全批量平均 "
                   f"{main['proposed']:.3f} 秒。按整批均值计算，耗时降低 {main['pct']:.1f}%"
                   f"（配对 95% 区间 {format_ci(main['pct_lo'],main['pct_hi'])}%）。{verdict}")
    table["CORE"]="\n".join(["|基线|基线秒|本法秒|节省秒 [95%]|节省 % [95%]|平均票数 基线 / 本法|平均生成 token 基线 / 本法|",
                       "|---|---:|---:|---:|---:|---:|---:|"]+[
        f"|{LABEL[r['baseline']]}|{r['base']:.3f}|{r['proposed']:.3f}|{r['delta']:.3f} {format_ci(r['delta_lo'],r['delta_hi'],3)}|"
        f"{r['pct']:.1f} {format_ci(r['pct_lo'],r['pct_hi'])}|{r['base_tickets']:.2f} / {r['safe_tickets']:.2f}|{r['base_tokens']:.1f} / {r['safe_tokens']:.1f}|"
        for r in cmps if r["split"]=="test"])
    table["TAIL"]="\n".join(["|策略|端点一致|金标正确|单票 p95 毫秒|题级 p95 毫秒|GPU 忙碌 %|有效覆盖 %|严格首锁后额外票|本规则首停后额外票|",
                         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]+[
        f"|{LABEL[m]}|{r['agreement']}/{r['nq']}|{r['correct']}/{r['nq']}|{r['p95_ms']:.0f}|{r['q95_ms']:.0f}|"
        f"{format(r['gpupct'],'.1f') if r['gpupct'] is not None else '缺测'}|{r['coverage_pct']:.1f}|{r['strict_over']}|{r['own_over']}|"
        for m,r in test.items()])
    table["ACC"]="\n".join(["|数据|K|正确/题数|准确率 % [95% Wilson]|提前锁对|提前锁错（其中无效）|到上限|无效获胜|无效票/总票|",
                        "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]+[
        f"|{DATASET[r['dataset']]}|{r['k']}|{r['correct']}/{r['n']}|{r['accuracy_pct']:.1f} {format_ci(r['wilson_lo'],r['wilson_hi'])}|"
        f"{r['early_correct']}|{r['early_wrong']}（{r['early_invalid']}）|{r['at_cap']}|{r['invalid_winners']}|{r['invalid_votes']}/{r['votes']}|"
        for r in qual if r["rule"]=="strict"])
    main_q=[r for r in qual if r["k"]==cfg["live_k"] and r["rule"]=="strict"]
    table["QUALITY_NOTE"]=(f"K={cfg['live_k']} 的严格策略提前锁定 {sum(r['early_correct'] for r in main_q)} 个正确赢家和 "
                           f"{sum(r['early_wrong'] for r in main_q)} 个错误赢家。全体题中有 {sum(r['invalid_winners'] for r in main_q)} 个无效类赢家。"
                           "这组结果反映小模型在短数字作答协议上的表现。统计早停在三个 K 下逐数据源的质量和端点差异也已留档。[完整质量表](results/quality.csv)")
    invalid=[r for r in form if r["k"]==cfg["live_k"]]
    table["QUALITY_NOTE"]+=(f" 在 {sum(r['invalid'] for r in invalid)} 条无效票中，{sum(r['invalid_limit'] for r in invalid)} 条达到生成上限，"
                           f"{sum(r['invalid_eos'] for r in invalid)} 条正常遇到 EOS。[解析与截断](results/format_diagnostics.csv)")
    table["DEV"]="\n".join(["|开发策略（K=16）|每块秒|每块票|端点一致|","|---|---:|---:|---:|"]+
        [f"|{LABEL[r['policy']]}|{r['wall']:.3f}|{r['requests']:.2f}|{r['agreement']}/{r['nq']}|" for r in agg if r["split"]=="dev"])
    def simtable(rr):
        return "\n".join(["|场景|K|槽|块数|逐票|安全批量|节省量 [95%]|节省 % [95%]|平均票数（两法相同）|",
                     "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]+[
            f"|{scenario_label(r['scenario'])}|{r['k']}|{r['slots']}|{r['n']}|{r['base']:.2f}|{r['proposed']:.2f}|{r['delta']:.2f} {format_ci(r['delta_lo'],r['delta_hi'],2)}|"
            f"{r['pct']:.1f} {format_ci(r['pct_lo'],r['pct_hi'])}|{r['requests']:.2f}|" for r in rr])
    table["REPLAY"]=simtable([r for r in sim if (r["scenario"]=="mixed" and (r["k"]==8 or r["slots"]==3)) or (r["scenario"]=="backlog8" and r["k"]==8 and r["slots"]==3)])
    table["STRESS"]=simtable([r for r in stress if r["scenario"].endswith(("_q2","_q8"))])
    mix={r["slots"]:r for r in sim if r["scenario"]=="mixed" and r["k"]==8}
    backlog=next(r for r in sim if (r["scenario"],r["k"],r["slots"])==("backlog8",8,3))
    reverse=next(r for r in sim if (r["scenario"],r["k"],r["slots"])==("mixed_reversed",8,3))
    table["REGIME_NOTE"]=(f"两题 K=8 时，一槽的平均节省为 {mix[1]['pct']:.1f}%，三槽为 {mix[3]['pct']:.1f}%，"
                          f"六槽为 {mix[6]['pct']:.1f}%。三槽积压八题时为 {backlog['pct']:.1f}%（仅 {backlog['n']} 个大块）。"
                          "这项比较隔离了票级并发和尾部空槽，对跨槽数的物理服务速度仍需实测。")
    table["REGIME_NOTE"]+=f" 同样为三槽两题，实机降幅为 {main['pct']:.1f}%，小于重放值。"
    table["REGIME_NOTE"]+=(f" 实机固定 GSM 题先进入轮转。探索性地对调重放的初始题序，三槽降幅为 {reverse['pct']:.1f}%"
                           f"（95% 区间 {format_ci(reverse['pct_lo'],reverse['pct_hi'])}%）。")
    si={r["scenario"]:r for r in stress}
    table["STRESS_NOTE"]=(f"两题高共识且长度接近时平均节省 {si['high_uniform_q2']['pct']:.1f}%。同一票流加入长任务后为 "
                          f"{si['high_long_q2']['pct']:.1f}%。近似平票且含长任务时，两题与八题分别为 "
                          f"{si['near_long_q2']['pct']:.1f}% 和 {si['near_long_q8']['pct']:.1f}%。"
                          "重放中的工作量完全相同，差异由任务排列、同题等待和可用槽数共同决定。")
    table["ABLATION"]="\n".join(["|基线|基线秒|本法秒|节省秒 [95%]|节省 % [95%]|票 基线 / 本法|token 基线 / 本法|",
                         "|---|---:|---:|---:|---:|---:|---:|"]+[
        f"|{LABEL[r['baseline']]}|{r['base']:.2f}|{r['proposed']:.2f}|{r['delta']:.2f} {format_ci(r['delta_lo'],r['delta_hi'],2)}|{r['pct']:.1f} {format_ci(r['pct_lo'],r['pct_hi'])}|"
        f"{r['base_tickets']:.2f} / {r['safe_tickets']:.2f}|{r['base_tokens']:.1f} / {r['safe_tokens']:.1f}|" for r in ablations])
    exacts=[r for m,r in test.items() if m!="asc"]
    table["AUDIT"]=(f"审计覆盖 {audit['reference_votes']} 条完整参考采样和 {audit['measured_votes']} 条实机计时请求（含开发集）。"
                    f"{audit['out_of_order_timed']} 条计时请求在同题更早票尚未提交时返回。测试中七种精确早停调度加完整预算组共核对 "
                    f"{sum(r['nq'] for r in exacts)} 个策略–题目端点，分歧 {sum(r['nq']-r['agreement'] for r in exacts)} 个。"
                    f"本文与严格逐票各发 {test['safe']['tickets']} 票、生成 {test['safe']['token_total']} 个 token。")
    ac=test["asc"]
    table["ASC"]=f"ASC(.95) 与完整 K 票有 {ac['nq']-ac['agreement']}/{ac['nq']} 个测试端点不同，实际正确 {ac['correct']}/{ac['nq']}。"
    li=next(x for x in cmps if x["baseline"]=="li_safe" and x["split"]=="test")
    table["STRONG"]=(f"平票感知的安全批量平均耗时 {li['base']:.3f} 秒。本法相对它的节省为 {li['pct']:.1f}%"
                     f"（95% 区间 {format_ci(li['pct_lo'],li['pct_hi'])}%）。该比较是次要分析。")
    rr=next(x for x in tail if x["metric"]=="request")
    table["TAIL_NOTE"]=(f"主比较的单票 p95 从 {rr['strict1']:.0f} 增至 {rr['safe']:.0f} 毫秒，差 {rr['delta']:.0f} 毫秒"
                        f"（按块配对的 95% 区间 {format_ci(rr['lo'],rr['hi'],0)}）。整批完工时间与单次请求的尾延迟方向可以不同。"
                        "[尾延迟与利用率区间](results/tail_uncertainty.csv)")
    table["CONFIRM"]=confirmation or "独立确认配置、互斥的题目清单和执行入口已保存。[扩展约定](config/EXPANDED.md)"
    table["BACKLOG"]=backlog_note or "八题积压的实机消融设计见独立配置。[实验配置](config/backlog-ablation.json)"
    template=(ROOT/"paper/template.md").read_text(encoding="utf8")
    for name,value in table.items(): template=template.replace("{{"+name+"}}",value)
    assert "{{" not in template
    return template

def report(source,out,paper,config,data,confirmation=None,backlog_note=None):
    cfg=read_json(config)
    fingerprint=digest(config.read_text(encoding="utf8")+(data/"questions.jsonl").read_text(encoding="utf8"))
    if read_json(source/"identity.json")!={"study":cfg["study"],"sha256":fingerprint}:
        raise ValueError("configuration and question manifest do not identify these logs")
    rows={q["qid"]:q for q in lines(data/"questions.jsonl")}
    raw,qs,summary,bank,audit=audit_input(source,rows,cfg)
    out.mkdir(parents=True,exist_ok=True)
    write_json(out/"audit.json",audit)
    if not audit["complete_blocks"]["test"]: raise ValueError("no complete test block")
    ag=aggregate(raw,summary)
    write_json(out/"experiment_cost.json",experiment_cost(raw,bank,rows))
    comparisons_=comparisons(summary,cfg)
    qualities=quality(bank,rows,cfg)
    tail=tails(raw,summary,cfg)
    form=formats(bank,rows,cfg["replay_k"])
    sims=list(empirical(bank,rows,cfg))
    stress=list(stresses()) if cfg["study"]=="pilot-v1" else []
    # Secondary sensitivity intervals also use paired workloads, with a smaller fixed draw count.
    sc=pattern_comparisons(sims,2000,cfg["bootstrap_seed"])
    st=pattern_comparisons(stress,2000,cfg["bootstrap_seed"])
    ablations=ablation_table(sims,cfg)
    for name,rr in [("physical_blocks",summary),("physical_questions",qs),("physical_summary",ag),
                    ("physical_comparisons",comparisons_),("quality",qualities),("replay_comparisons",sc),("replay_ablations",ablations),
                    ("tail_uncertainty",tail),("format_diagnostics",form)]:
        csv_file(out/(name+".csv"),rr)
    write_lines(out/"replay_workloads.jsonl.gz",sims)
    if stress:
        csv_file(out/"stress_comparisons.csv",st)
        write_lines(out/"stress_workloads.jsonl.gz",stress)
    changed=[]
    for q in qs:
        if q["split"]=="test" and not q["agree"]:
            tape=[j["answer"] for j in bank[q["qid"]][:q["k"]]]
            changed.append(dict(qid=q["qid"],policy=q["policy"],k=q["k"],tape=tape,minimal=shorten_switch(tape)))
    write_json(out/"observed_switches.json",changed)
    paper.parent.mkdir(exist_ok=True,parents=True)
    if cfg["study"]=="pilot-v1":
        manuscript=render_paper(cfg,ag,comparisons_,qualities,sc,st,ablations,audit,tail,form,confirmation,backlog_note)
    else:
        from .confirmation import confirmation_report
        manuscript,confirmation=confirmation_report(cfg,ag,comparisons_,qualities,audit,tail)
    paper.write_text(manuscript,encoding="utf8",newline="\n")
    print(f"Audited {audit['reference_votes']} reference and {audit['measured_votes']} timed tickets; wrote {paper.name}.")
    return confirmation

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=ROOT/"logs/pilot-stable")
    p.add_argument("--out",type=Path,default=ROOT/"results")
    p.add_argument("--paper",type=Path,default=ROOT/"PAPER.md")
    p.add_argument("--config",type=Path,default=ROOT/"config/pilot-stable.json")
    p.add_argument("--data",type=Path,default=ROOT/"data")
    a=p.parse_args()
    report(a.source,a.out,a.paper,a.config,a.data)
