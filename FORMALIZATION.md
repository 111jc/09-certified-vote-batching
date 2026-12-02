# Lean 定理与运行时边界

Lean 4.19.0 随附的自然数、列表和 omega 足以完成本题证明。每个 #print axioms 的实际结果见 [构建记录](logs/lean-build.txt)。核心锁定、票差增长和安全波仅涉及标准内核公理。有界自然数评分的最大元存在性使用经典选择。scripts/proof.py 检查报告中的实际公理集合。

|命题|Lean 中的表述|实现与可运行检验|
|---|---|---|
|空前缀、无限类别及零票对手|pair_exists 仅要求能指出两个不同类别，即使答案集合无限，每个前缀的计数有上界，故可取两个不同的前两名。empty_gap 给空列表票差零。|votes.top 以零补足第二名。test_absent_tie_and_example 涵盖新整数、无效类、空状态与 8 比 2 示例。|
|严格证书|strict_lock 对每个与赢家不同的类别证明其续票计数严格较小，允许长度最多 R 的任意后缀。locked_winner 将此推到任意按最高票选择的终局函数。before_half_not_strict 给出前半预算内无法严格领先的界。|votes.certified(strict) 和 first_stop。test_all_tapes 穷举 K=1 至 7 的三类票流。|
|波宽、换领先者、并列|gap_growth 对扩展前后任意合法的前两名证明票差增长至多为续票长度。no_early_lock 处理 j<b 的各前缀。width_bounds 保证进展，width_le_until_trigger 把严格首锁放在本轮边界或之后。all_leader_growth 与 width_tight 给出全部投旧领先者的可达边界。|votes.safe_width、scheduler.width。test_all_tapes 比较安全波的累计到达位置与严格逐票位置。|
|平票感知基线的批量|tie_lock_requires_gap 证明任何能阻止所有对手超过领先者的条件必须满足 m≥R。no_early_tie_lock 排除保守批量之前每个正长度前缀达到这一必要条件。已发表的精确证书见 Li 与 Li Cor. 5.1。|votes.certified(li)、li1/li4/li_safe。test_sharp_open_certificate 穷举有限前缀、含一个更高优先级的新类别的续列，比较可达赢家个数。|
|乱序收齐后仍为原序前缀|ValidBuffer 假设收到的每个 (i,x) 都等于原票流 i 对应的值。commit_buffered 只提交下一个票号，committed_prefix 由归纳推出后缀存在，ordered_lock 作用于完整原票流。ordered_terminal 在到上限时对任何固定平票函数成立。|Dispatcher.owners、每题 buffer/committed 和单调 issued。test_wave_and_ownership、test_out_of_order 及全量时序审计分别检查重复回执、跨槽乱序与发票唯一。|

Python 的类别为所有规范整数加一个无效符号，因而“至少两个类别”自动满足。K≥1，单位票，没有撤票。终局先按票数、再按整数升序，无效类平票在最后。Lean 中唯一赢家自动服从任意确定性的平票规则，到上限时相同完整列表也交给同一选择函数。独立同分布、时间分布和模型正确性均不进入定理前提。

形式化覆盖抽象提交关系。Python 服务、网络、GPU 驱动和时间测量由事件日志与交叉复跑检验。三个槽的物理执行需要同一票号对应同一生成轨迹。开发阶段保留的分歧展示了这一前提的作用。[证明源码](VoteBatch.lean) · [调度器](study/scheduler.py) · [事件审计](study/audit.py) · [测试](tests/test_voting.py)
