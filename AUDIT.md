# 第 09 题终审报告

**判定：通过，以独立研究报告和软件复现包发布。** 审核日期为 2026-12-03。发行范围为单一课题，作者为梁家聪（Jiacong Liang）。本报告将固定票流上的数学保证、已测设备上的效应和离散事件重放分开核验。两份 IEEE 论文共用数学环境、表格行、绘图数据和参考文献。

## 主要主张、证据和结论

|主张（摘要与正文）|对照或必要假设|原始证据与复核入口|终审结果|
|---|---|---|---|
|严格领先超过剩余票数后，任意续票保持当前赢家|单位票，至少两个可区别的类，确定性平票次序。允许未见类、并列和非独立票。续列长度至多 R。|[Lean 源码](VoteBatch.lean)：pair_exists、strict_lock、locked_winner。运行 `python scripts/proof.py`。|通过。终局平票用同一选择函数结算；严格证书已归于前作。|
|式 (1) 的前 b−1 票均无法严格锁定；当 b<R 时这个上限可达到|新旧最高票类别可以不同。空前缀取零票差，给旧领先者追加全部新票即得到紧性见证。|gap_growth、no_early_lock、width_bounds、width_le_until_trigger、all_leader_growth、width_tight；[穷举测试](tests/test_voting.py)。|通过。最大性是“避免超过首次严格锁定”的最大安全窗口。工期最优性另由实测和反例检验。|
|乱序采样给出同一有序前缀和同一决策|缓冲中的值与源票号相符，只提交下一票。同一题使用同一不可变票序列。|commit_buffered、committed_prefix、ordered_lock、ordered_terminal；[调度实现](study/scheduler.py) 与 [逐事件断言](study/audit.py)。|通过。Lean 验证抽象提交关系，运行时检查槽所有权、连续票号、无重复回执、原文和 token ID。|
|安全批量与严格逐票的调用量和赢家相同|共享公平队列、三槽、一题同一票号序列。完整参考每题 32 票；实机取指定前缀。|[小试](logs/pilot-stable) 和 [确认组](logs/expanded) 的 bank 与 live，及 [独立制表](scripts/paper_data.py)。|两轮分别 32/32、128/128 对齐。每法分别 213 票/1,103 token，1,698 票/7,449 token。|
|K=8、每批两题，工期平均下降 11.82%|16 个互斥题块；分母为逐票工期均值。判据要求 95% 区间下限大于 5%。|[配对原始指标](results/physical_blocks.csv) 和 [比较表](results/physical_comparisons.csv)，原始数据入口同上。|1.9793→1.7453 秒，绝对节省 0.2339 秒，区间 [0.0643, 0.4790] 秒。降幅区间 [3.72%, 19.04%] 跨 5%。只支持该设备上的正向差异。|
|K=16 独立确认组在预定 ±5% 带内|64 个不同的两题块；同块配对，未合并 K=8 结果。|[确认比较表](results/expanded/physical_comparisons.csv) 与 [确认逐题](results/expanded/physical_questions.csv)。|2.6176→2.5386 秒，节省 0.0790 秒 [0.0443, 0.1118]，3.02% [1.68%, 4.28%]。按约定属于实用等效。更换 K 同时更换了题组与运行时段，故无 K 的单因果推断。|
|强对照和质量参照|Li 的已见对手平票优先级条件与未见类保护，另有本文的 Li 安全批量适配。ASC 使用作者 Beta(.95)。统一无效类，开销计全部已发票。|[证书代码](study/votes.py)、[九组实机汇总](results/expanded/physical_summary.csv)、ASC 的独立有理数积分测试。|K=16 强适配 2.4870 秒、1,669 票，本文相对节省 −2.08% [−3.84%, 0.04%]。ASC 发 1,614 票，本次端点全部一致，但四个一再四个零构成 K=8 的最短二类反例。|
|用票一致仍可能出现尾延迟代价|单票 p95 取完整 HTTP 请求最近秩，按整块重抽 2,000 次；PDH 对服务进程按物理引擎聚合。|[小试尾部指标](results/tail_uncertainty.csv)、[确认组](results/expanded/tail_uncertainty.csv)、[原始窗口](logs/expanded/live/test)。|小试 505→791 ms，确认 358→571 ms，确认差值 213 ms [181, 242]。确认组 GPU 忙碌从 94.6% 到 97.5%。这是忙碌时间，覆盖不足的块另行处理。|
|八题积压下收益可反转|四块，每块复用小试八题；采样前已固定此次消融方案，分析动机来自小试。|[预定重组](config/backlog-ablation.json)、[实机记录](logs/backlog8)、[比较表](results/backlog_physical_comparisons.csv)。|4.1331→4.1677 秒，节省 −0.84% [−1.69%, −0.01%]，两法各 213 票。四块的区间离散；该结果只描述这次探索性重组。已修订极小秒数上限的显示精度。|
|固定时长重放与 GPU 实机可能相差很大|冻结同票服务时长，只改变队列和槽；图按同一面板、K、Q、S 配对。人工压力负载另列。|[绘图数据](paper/generated/forest.csv)、[小试重放](results/replay_comparisons.csv)、[确认重放](results/expanded/replay_comparisons.csv)、[受控压力](results/stress_comparisons.csv)。|小试三槽两题重放 38.0%，实机 11.82%。两题两槽 A=(2,1)、B=(1,2) 可使严格逐票/安全批量分别耗时 3/4 单位，均用四票。|
|端点相同与数学金标正确是不同问题|整数规范化，合法千位分组和全零小数可接受；其他输出投给同一个无效类。平票取最小整数，无效排后。|[程序与划分](study/dataset.py)、[小试质量](results/quality.csv)、[确认质量](results/expanded/quality.csv)，独立按全票及金标再次计数。|确认 GSM8K 1/64、自建 8/64。严格提前锁定 88 题，8 对、80 错；另 40 题到上限。短答上限与无效类聚集限制结果外推。|

## 独立性、基线与统计口径

- 初始冻结为 `8940966`；稳定设备配置与原始执行器冻结在 `a554efc`。初始 JSON 已给出 64 块 K=16 配置，初始方案正文将 K=8 定为实机主比较。具体扩展清单与执行计划于小试后、独立题生成前在 `3ce5b31` 冻结，论文称为后续确认。八题重组在 `634f970` 指定。
- 核对官方 GSM8K 固定提交的两个完整文件 SHA-256，以及 92 道题的源行、原文和整数金标。另 92 道题运行表达式重新计算金标。全部 184 道开发与测试题的 ID 和原文唯一，重建四组清单逐字节一致。相同算术模板会跨划分出现。模型预训练是否见过 GSM8K 无法从本研究判定。[上游核验](logs/upstream-audit.json)
- 调度器依据已按序提交的票数和固定队列决定发票，提示由题文构造。对照使用相同模型、种子、提示、采样链、填槽规则和总槽数；实际方法顺序在块内伪随机化。校验了完整参考、在途排空、seed/文本/token ID/终止原因、各组预算与首停成本。原论文的无效票可弃权，我们按本题规定保留为一类；这是协议复现。
- 主要差值为逐票均值减安全批量均值，百分比为两者均值之比计算的降幅。按互斥题块同步重抽 10,000 次，区间为逐项 percentile 95% 区间。次要比较不作多重性校正。相同种子、票、K 前缀或八题重组不作为新的独立题。每块每策略只计时一次，区间不覆盖跨机器或跨日方差。论文不把独立题目等同于独立设备噪声。
- 理论无需 iid。首次默认后端开发分歧保存在 [最小单票见证](logs/pilot/mismatch-dev-000-li4.json)，它的两次输出都无效而 token 不同。使用开发验证过的禁用 Vulkan FP16/合作矩阵、F32 KV 配置后才采主实验。统计证明的对象始终为同一给定票流。

## 实际重跑与来源

在无模型缓存的原 Git 归档 `90e7e72` 中新建 CPython 3.13.13 无第三方包 venv。离线复验通过 993 个文件的哈希、9 项测试、32 个重建输出和两轮完整票流审计。此后在干净检出使用校验过的原模型与官方二进制，另对首个开发块重新执行 full、strict1、safe、fixed4、li1、li_safe、asc 七组。140 条 GPU 请求均与原参考票逐 token 匹配。新耗时仅作设备与执行入口健康检查，论文中的时间效应来自原冻结测试。复跑分别使用 `python scripts/reproduce.py --lean` 和 `python scripts/review_smoke.py --out .cache/review-smoke`。[清洁验证输出](logs/final-review/original-reproduction.txt) · [新实机记录](logs/final-review/smoke)

用 Lean 4.19.0 重新运行 `lake build` 和 `lake env lean VoteBatch.lean`。17 项打印结果的依赖均在 propext、Quot.sound、Classical.choice 的许可集合内，严格锁定与前缀界只用标准内核依赖。源码检查无 sorry、admit、未证自设公理及绕过内核的声明。Python/HTTP/Vulkan 不在 Lean 验证范围内。[新公理清单](logs/final-review/lean-4.19.0.txt)

核对 Li 与 Li 的 Corollary 5.1 和附录 H.4。该文已有开放答案精确停止以及微批一、四和全并行实机对照。本文贡献限于严格窗口、顺序提交、同票流下共享槽的测量和适用范围。核对 Wang 等的自一致性、Aggarwal 等的 Beta 判据与作者代码、Certaindex 原会议论文、GSM8K 官方版本与 Qwen 官方模型。复查 ATEST、ReASC、BARS 的原文入口，未据检索作全领域首创声明。[Li 与 Li](https://arxiv.org/html/2610.01014v1) · [ASC](https://aclanthology.org/2023.emnlp-main.761/) · [Certaindex](https://proceedings.neurips.cc/paper_files/paper/2025/hash/d037fd021c9aace128b8ce25001cdb6c-Abstract-Conference.html) · [查新表](RELATED_WORK.md)

## 版式、署名与公开边界

中英文分别由 [en.tex](paper/en.tex)、[zh.tex](paper/zh.tex) 进入，均为 IEEEtran conference 默认双栏。两版正文共用 [article-common.tex](paper/article-common.tex)、[参考文献](paper/references.bib)、[数据表与图](paper/generated)。公式、定理假设、证书归属、方法、图表的分母和结论强度采用同一结构。原始事件重算与既有汇总交叉校验所有核心表。逐页检查记录见 [版面复核](paper/RENDER-CHECK.md)。

署名依用户确认的数学项目惯例为梁家聪（Jiacong Liang）。两版均披露作者提供研究任务、授权公开及 Codex 的具体协助。软件、证明和原数值数据沿用 MIT，新双语论文和原创图采用 CC BY 4.0，保留历史授权和原始第三方许可。无未经确认的单位、ORCID 或会议收录信息。[许可范围](LICENSE-SCOPE.md)

检查此前五次提交的 999 个不同 Git blob，压缩日志解压检索凭据格式和私人绝对路径，未发现匹配。发行树排除 .cache、模型、运行时、私人账户状态以及项目外文件。公开前对确切候选再次做文件清单、元数据、引用链接与干净归档复验。版本标签和正式站实际归档以发布回执为准。
