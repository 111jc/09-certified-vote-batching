# 最近工作及可检验差异

检索截点 2026-12-02。先核对给定四个入口，再沿 Li 与 Li 第 5 节、附录 A/B/H 的文献表回溯确定性截尾、self-consistency 和统计停止工作。用论文题名、exact locking / plurality / adaptive batch size / shared slots / early stopping / adaptive resource-aware test-time scaling 组合检索 arXiv、ACL、NeurIPS、公开作者实现，并检索引用原题名的后续工作。本表限定于核查到的公开材料；未定位到在相同票流、题间槽竞争和动态安全批量下报告整批完工时间的实验。

|工作与一手入口|共同点|已经覆盖的结论或实现|本研究检验的变量|
|---|---|---|---|
|S. Li、J. Li，2026，§5、附录 B.2/H.4。[论文](https://arxiv.org/html/2610.01014v1)|给定 K、固定平票顺序的逐路径结果保持|Cor. 5.1 的可达赢家单例给出精确证书；开放答案还需防未知对手。K=16 的逐票与固定四票已有实机实验，完全并行在其配置下可更快。|先在开发题按相同证书重做 K=16、微批 1/4 对照；新增共享槽、每轮安全发票上限、相同序列上的整批耗时、零额外票和乱序排空。|
|Aggarwal 等，EMNLP 2023，Adaptive-Consistency。[论文](https://arxiv.org/html/2305.11860v2) · [作者 Beta 代码](https://github.com/Pranjal2041/AdaptiveConsistency/blob/899ab565ebc561c8c16a2217b98224031f1ff1c0/adaptive_consistency/stopping_criterias.py)|根据当前头两名票数停采|Beta 停止估计后验置信度，可改变这一次完整采样的赢家。|固定 .95 同时计实机时间、端点变化及真实算术准确率。|
|Fu 等，NeurIPS 2025，Certaindex / Dynasor。[论文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/d037fd021c9aace128b8ce25001cdb6c-Abstract-Conference.html) · [作者实现](https://github.com/hao-ai-lab/Dynasor/tree/0d2f1b93a60e031cfc7fb43843d2b736b225960c)|多请求共享推理资源|以稳定度做早退、资源分配和 gang scheduling，并在推理服务测吞吐。|把目标换成逐题固定预算端点一致，固定公平服务次序，测波宽和积压数量。该系统作相关工作，统计参照选用 ASC。|
|Kim 等，Findings of ACL 2026，ReASC。[论文及附件](https://aclanthology.org/2026.findings-acl.1085/)|动态抽样、可微批执行|用回答可靠度与累计证据分配计算，考察批处理效率。|安全波只读票数，不需要轨迹置信度；比较相同票数时的并发耗时。|
|Kashaniyan、Jannesari，2026-10，ATEST。[作者预印本](https://arxiv.org/abs/2610.25519)|资源竞争下动态分配额外票|根据答案稳定性与在线设备成本分配预算，实测不同负载下的能耗和质量。|固定预算端点、同票回放、严格无超发的批量及跨题屏障。|
|BARS，2026-11。[作者预印本](https://arxiv.org/abs/2611.14171)|预算和提前终止|准许拒答，目标是未知分布下的多数识别和错误控制。|衡量一次已指定 K 票的实际输出和全批耗时。|

Li 与 Li 的开放答案实验中无效输出消耗调用但可弃票。本题把无效输出保留为一个普通类别。我们复现其“每一位已见对手加上全部剩余票，再加未知对手”的判定，统一使用本题平票规则。两种协议的数字不直接对齐。论文 HTML 与 GitHub 仓库题名检索未定位其官方实现；这里的 li1/li4 为按方程独立编写。作者的字母题、MMLU-Pro、最短路实机实验没有与这里相同的多题公平队列设置。

更早的线索包括 Bechhofer、Elmaghraby 与 Morse 1959 年的多项选择，以及 Alling 1963 年的确定性提前决策；它们均由 Li 与 Li 在方法定位中讨论。完整预算的多路径投票溯源至 Wang 等。数据入口固定到 OpenAI GSM8K 的指定提交。[Li 与 Li 附录 A](https://arxiv.org/html/2610.01014v1#A1) · [Self-Consistency](https://arxiv.org/abs/2203.11171) · [GSM8K 官方数据](https://github.com/openai/grade-school-math/tree/3101c7d5072418e28b9008a6636bde82a006892c)
