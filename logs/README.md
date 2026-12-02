# 原始记录与派生量

- hardware.json 是本机硬件与剩余空间快照。dev_smoke.json 保存首次三槽单票探针，dev_repetition.json 保存默认后端开发反例的跨槽重复诊断。
- pilot/ 保存遇到同票号生成漂移时中止的初始开发运行。mismatch-dev-000-li4.json 并排给出两条生成，索引为零基。该次计时排除在结果表之外。
- pilot-stable/ 与 expanded/ 分别对应冻结的 K=8 小试和互斥题集上的 K=16 确认。identity.json 绑定配置文本与完整问题清单。warm_*.json 记录跨槽预热核对，backend_*.json 记录实际驱动能力和卸载层数。
- bank/{dev,test}/NNN.jsonl.gz 每行是一条完整参考生成。每题 32 行。物理完成顺序即文件行序。用 (qid,index) 恢复该题的固定票流。
- live/{dev,test}/NNN-policy.jsonl.gz 每个文件有一条整批记录。order 是该块冻结后伪随机打乱的实机策略次序。elapsed_s 以单调墙钟记录从开放调度到全部收齐。questions 保存该题决定时的有序前缀、赢家、已发票数与决定时间。jobs 按调度器收到结果的顺序保存。gpu 是每个完整采样窗口内、服务进程按物理引擎合计的 PDH 百分比。
- 每个请求均含 qid、index、seed、slot、raw、answer、token_ids、tokens、prompt_tokens、stop_type、engine_ms、latency_s、start_s、end_s、received_s、committed。index 从 0 开始。tokens 为推理引擎计费生成数，并与 token_ids 长度核对，实际遇到 EOS 的生成包含其 token ID。engine_ms 包含引擎返回的提示与解码分项，以及相应速率。latency_s 包含 HTTP 请求时间。start_s、end_s、received_s 均相对该批起点。committed 是本次收到后已经按原序提交的票数。
- counterexamples.json 保存最小二类反例、错误放宽证书、错误多发一票、ASC 变化，以及固定公平队列的耗时反例。lean-build.txt 保存实际 lake build 和核心定理逐项公理报告。
- results/ 中的 physical_blocks.csv、physical_questions.csv 和 comparisons 系列表由上述事件直接生成。replay_workloads、stress_workloads 为离散事件层的各工作负载汇总，model-derived 的 duration 来自 bank 中对应票的 latency_s。扩展确认的派生数据位于 results/expanded/。所有发行文件的哈希见 SHA256SUMS。

每题所有策略只读取已收齐的有序前缀。新票的种子由 qid 和 index 唯一标识。离线审计另行读取完整轨迹，检查原文、token、类别、终局、时间戳、槽所有权、无重复票号及不同停止规则的发票成本。

backlog8/ 沿用 pilot-stable 的参考库，把同一组测试题重排为八题工作负载，保存三个策略各四次独立计时。experiment_cost.json 分开发票库和计时请求的票数与 token 数，汇总的墙钟秒为所有完整计时批次的耗时之和。upstream-audit.json 给出从官方文件核对原文与金标、重新执行算术程序并重建四个划分的结果。
