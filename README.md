# 保持最终票选结果的并行采样

为 K 票相对多数表决安排共享采样槽。当前领先票差 m 大于剩余票数 R 时停止，否则为该题授权至多 `min(R, 1 + (R-m)//2)` 票，按固定公平队列发出。每轮最后一票之前都无法触发严格锁定，因此该策略与严格逐票消耗同一前缀。速度还取决于积压题数、任务长度和排队次序。

[中文论文 PDF](paper/zh.pdf) · [English paper PDF](paper/en.pdf) · [中英文论文构建方法](paper/BUILD.md) · [终审报告](AUDIT.md)

**Parallel Sampling That Preserves a Fixed-Budget Plurality Vote** · 梁家聪（Jiacong Liang）· 双语研究报告与软件复现包 v1.0.0。两题三槽下，K=8 小试节省 11.82%（95% 区间 3.72%–19.04%），K=16 独立确认节省 3.02%（1.68%–4.28%）。八题积压的四块探索性实机比较平均慢 0.84%。安全批量在两组独立题上的 160 个端点均与完整预算一致。

[GitHub Release v1.0.0](https://github.com/111jc/09-certified-vote-batching/releases/tag/v1.0.0) · [复现包版本 DOI 10.5281/zenodo.24773494](https://doi.org/10.5281/zenodo.24773494) · [归档与文件校验回执](RELEASE_RECEIPT.md)

[完整实验记录与详细表](PAPER.md) · [独立确认实验](paper/CONFIRMATION.md) · [最近工作对照](RELATED_WORK.md) · [Lean 定理与边界](FORMALIZATION.md) · [引用元数据](CITATION.cff)

## 一条最小复现命令

在仓库根目录使用 CPython 3.13.13 运行。离线入口依次校验 SHA-256、数据划分和种子，运行穷举与乱序测试，逐条审计真实生成，再把论文和表格重建至临时目录作字节比较。压缩表比较解压后的 JSONL 字节。只依赖标准库。

```sh
python scripts/reproduce.py
```

已安装固定 Lean 工具链时，运行 `python scripts/reproduce.py --lean` 同时做一次新的内核构建和公理审计。也可单独运行 `lake build` 和 `lake env lean VoteBatch.lean`。固定版本由 lean-toolchain 指定。

## 研究设计与证据

|内容|入口|
|---|---|
|最初的预登记、最小有意义差异、抽样预算|[初始协议](PREREGISTRATION.md)，Git 8940966|
|默认设备分歧、稳定配置的冻结|[开发记录](DEVELOPMENT_FREEZE.md)，Git a554efc|
|独立题集、确认配置的冻结|[确认执行记录](config/EXPANDED.md)，Git 3ce5b31|
|原始轨迹、实机事件与 GPU 计数器|[字段及目录说明](logs/README.md)|
|按整批配对的时延与成本|[K=8](results/physical_comparisons.csv) · [K=16](results/expanded/physical_comparisons.csv)|
|真实数学正确率、无效率、错误锁定|[小试质量](results/quality.csv) · [确认质量](results/expanded/quality.csv)|
|单槽、积压效应、长短任务、各微批|[八题积压实机](results/backlog_physical_comparisons.csv) · [实测票流重放](results/replay_comparisons.csv) · [受控压力实验](results/stress_comparisons.csv) · [微批消融](results/replay_ablations.csv)|
|反例与 Lean 内核日志|[最小反例](logs/counterexamples.json) · [开发生成漂移](logs/pilot/mismatch-dev-000-li4.json) · [构建输出](logs/lean-build.txt)|
|文件校验与上游数据校验|[发行清单](SHA256SUMS) · [GSM8K 官方原始文件 SHA-256](data/upstream.json)|

## 新采样与复算

下列实机命令面向 Windows x64、Vulkan 和一个能容纳三个相同小模型上下文的 GPU。本次设备为 Radeon 780M。服务仅监听本机。重跑会产生新墙钟记录，使用新的输出目录。请求按票号逐一核对已保存的参考生成。

```sh
python scripts/fetch.py gsm model runtime
python -m study.dataset --out .cache/split-pilot
python -m study.live dev --config config/pilot-stable.json --data .cache/split-pilot --output .cache/new-pilot
python -m study.live test --config config/pilot-stable.json --data .cache/split-pilot --output .cache/new-pilot
python -m study.report --config config/pilot-stable.json --data .cache/split-pilot --source .cache/new-pilot --out .cache/new-tables --paper .cache/new-pilot.md
```

独立 K=16 确认配置使用 8 个开发块与 64 个测试块，排除小试使用过的原始行和相同题文。每题参考库 K=32。两次试验的原始时延分开分析。

```sh
python -m study.dataset --config config/expanded.json --out .cache/split-expanded
python -m study.live dev --config config/expanded.json --data .cache/split-expanded --output .cache/new-expanded
python -m study.live test --config config/expanded.json --data .cache/split-expanded --output .cache/new-expanded
python -m study.report --config config/expanded.json --data .cache/split-expanded --source .cache/new-expanded --out .cache/new-expanded-tables --paper .cache/new-expanded.md
```

从随仓库归档的日志重新出表可运行 `python scripts/tables.py --destination .cache/rebuilt`。从固定的官方 GSM8K 文件复核题文和金标可运行 `python scripts/audit_inputs.py --fetch`。Python 的 assert 负责事件不变量检查，请使用普通解释器模式。实机计时、固定轨迹的离散事件重放、合成服务时间分别记录。合成票和服务时间仅用于受控压力实验。

另一次探索性实机消融将同一批小试题重组为四个八题批次。归档配置固定于 Git 634f970，可运行 `python -m study.backlog --output .cache/new-backlog` 复跑。该分析使用与小试相同的题，题目样本量按原清单计算。

## 文件与许可

study/votes.py 实现规范化、严格锁定、Li 精确证书和 ASC。study/scheduler.py 同时驱动物理和逻辑时钟的分派。study/audit.py 独立验证全量请求与槽位轨迹。study/report.py、study/secondary.py 和 study/confirmation.py 生成表格与论文。K=32 在归档票流上复算，主表使用真实 GPU 生成。

原创代码、证明和自建数据采用 MIT，新双语 IEEE 格式研究报告和原创图采用 CC BY 4.0。既往 MIT 授权继续有效。GSM8K 的 MIT 声明、官方模型的 Apache-2.0 许可和推理引擎的 MIT 声明均随仓库存档。大文件位于被 Git 忽略的 .cache，发行内容包括固定版本的获取程序。[依赖与再分发说明](DEPENDENCIES.md) · [许可适用范围](LICENSE-SCOPE.md)
