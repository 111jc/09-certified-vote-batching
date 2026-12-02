"""Report the preregistered, disjoint K=16 experiment on its own scale."""
from .report import DATASET, LABEL, format_ci

def confirmation_report(cfg, aggregate, comparisons, quality, audit, tail):
    test={r["policy"]:r for r in aggregate if r["split"]=="test"}
    cmp={r["baseline"]:r for r in comparisons if r["split"]=="test"}
    main,li=cmp["strict1"],cmp["li_safe"]
    safe=test["safe"]
    full_run=main["n"]==cfg["test_blocks"] and not audit["failure_witnesses"]
    if not full_run:
        finding="确认运行未覆盖全部预定配对块，完整块上的区间仅描述已执行部分。"
    elif main["pct_lo"]>5:
        finding="降幅区间下限超过 5%，该确认配置达到预设的有意义加速标准。"
    elif main["pct_lo"]>=-5 and main["pct_hi"]<=5:
        finding="整个区间落在 ±5% 内，该配置达到预设的等效标准。"
    elif main["pct_hi"] < -5:
        finding="整个区间低于 −5%，该配置出现有意义的退化。"
    elif main["pct_lo"]>0:
        finding="数据支持耗时下降，区间下限仍低于 5% 的有意义差异阈值。"
    else:
        finding="区间不足以确定有意义的加速或等效。"
    headline=(f"独立 K={cfg['live_k']} 测试完成 {main['n']}/{cfg['test_blocks']} 个两题工作负载。"
              f"严格逐票和安全批量各发 {safe['tickets']} 票、生成 {safe['token_total']} 个 token。"
              f"完整票选端点一致 {safe['agreement']}/{safe['nq']}。"
              f"整批平均耗时从 {main['base']:.3f} 秒变为 {main['proposed']:.3f} 秒，节省 {main['delta']:.3f} 秒"
              f"（95% 区间 {format_ci(main['delta_lo'],main['delta_hi'],3)}），相对节省 {main['pct']:.1f}%"
              f"（95% 区间 {format_ci(main['pct_lo'],main['pct_hi'])}%）。{finding}")
    strong=(f"Li 证书安全批量平均 {li['base']:.3f} 秒。本法相对该强对照的节省为 {li['pct']:.1f}%"
            f"（95% 区间 {format_ci(li['pct_lo'],li['pct_hi'])}%）。")
    acc=[r for r in quality if r["k"]==cfg["live_k"] and r["rule"]=="strict"]
    acc_note="完整端点的金标正确数为 "+"、".join(f"{DATASET[r['dataset']]} {r['correct']}/{r['n']}" for r in acc)+"。"
    problem=""
    if audit["failure_witnesses"]:
        problem=" 检出的跨次轨迹分歧文件为 "+"、".join(audit["failure_witnesses"])+"。"
    brief=headline+" "+strong+" "+acc_note+problem+" [确认实验全部对照与成本](paper/CONFIRMATION.md)"
    body=["# 独立 K=16 确认实验","",headline,"",strong+" "+acc_note+problem,"",
          "输入清单在生成这些题的开发与测试输出前单独提交，初始预登记已指定 64 个新块和 K=16。该运行与 K=8 小试使用不同题，区间按新题块独立计算。"
          "[确认清单](../data/expanded/questions.jsonl) · [冻结记录](../config/EXPANDED.md)","",
          "## 物理完工时间与计费工作量","",
          "|基线|基线秒|本法秒|节省秒 [95%]|节省 % [95%]|每块票数 基线 / 本法|每块 token 基线 / 本法|",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for m,r in cmp.items():
        body.append(f"|{LABEL[m]}|{r['base']:.3f}|{r['proposed']:.3f}|{r['delta']:.3f} {format_ci(r['delta_lo'],r['delta_hi'],3)}|"
                    f"{r['pct']:.1f} {format_ci(r['pct_lo'],r['pct_hi'])}|{r['base_tickets']:.2f} / {r['safe_tickets']:.2f}|"
                    f"{r['base_tokens']:.1f} / {r['safe_tokens']:.1f}|")
    body.extend(["","## 端点、尾延迟与 GPU 利用率","",
                 "|策略|端点一致|数学正确|单票 p95 毫秒|题级 p95 毫秒|GPU 忙碌 %|有效覆盖 %|超严格首停票|超本规则首停票|",
                 "|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for m,r in test.items():
        gpu=f"{r['gpupct']:.1f}" if r["gpupct"] is not None else "缺测"
        body.append(f"|{LABEL[m]}|{r['agreement']}/{r['nq']}|{r['correct']}/{r['nq']}|{r['p95_ms']:.0f}|{r['q95_ms']:.0f}|"
                    f"{gpu}|{r['coverage_pct']:.1f}|{r['strict_over']}|{r['own_over']}|")
    rt=next(x for x in tail if x["metric"]=="request")
    body.extend(["",f"安全批量相对严格逐票的单票 p95 差为 {rt['delta']:.0f} 毫秒（配对块 95% 区间 {format_ci(rt['lo'],rt['hi'],0)}）。"
                 "核查覆盖该运行已收集的 "+str(audit["reference_votes"])+" 条参考票及完整块中的 "+str(audit["measured_votes"])+" 条计时请求。",
                 "","## 独立数学金标","",
                 "|数据|K|端点正确|准确率 % [95% Wilson]|提前锁对|提前锁错|到上限|无效类赢家|",
                 "|---|---:|---:|---:|---:|---:|---:|---:|"])
    for r in quality:
        if r["rule"]=="strict":
            body.append(f"|{DATASET[r['dataset']]}|{r['k']}|{r['correct']}/{r['n']}|{r['accuracy_pct']:.1f} {format_ci(r['wilson_lo'],r['wilson_hi'])}|"
                        f"{r['early_correct']}|{r['early_wrong']}|{r['at_cap']}|{r['invalid_winners']}|")
    body.extend(["","主区间、次要指标与 GPU 采样的定义沿用主文。K=8/32 的该批次数据来自固定参考库前缀，GPU 完工时间比较对应 K=16。"
                 "[逐块原始指标](../results/expanded/physical_blocks.csv) · [逐题结果](../results/expanded/physical_questions.csv) · "
                 "[压力与消融表](../results/expanded/replay_ablations.csv) · [审计](../results/expanded/audit.json)",""])
    return "\n".join(body),brief
