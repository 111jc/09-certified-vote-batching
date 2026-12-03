# 第 09 题公开发布回执

**保持固定预算票选结果的并行采样 / Parallel Sampling That Preserves a Fixed-Budget Plurality Vote**

梁家聪（Jiacong Liang）· 2026-12-03 · 双语研究报告与软件复现包

|项目|核验结果|
|---|---|
|公开仓库与 Release|[111jc/09-certified-vote-batching](https://github.com/111jc/09-certified-vote-batching) · [v1.0.0](https://github.com/111jc/09-certified-vote-batching/releases/tag/v1.0.0)，2026-12-03 15:59（北京时间）公开|
|标签与审核提交|`v1.0.0` 的附注标签对象为 `dd706db8488ac52dabab718e5c8d2e5da8b93266`，解引用到提交 [`acb670ca4ac127e2b83e10a5dc5433843d196d0e`](https://github.com/111jc/09-certified-vote-batching/commit/acb670ca4ac127e2b83e10a5dc5433843d196d0e)|
|Zenodo 正式站|[公开记录 24773494](https://zenodo.org/records/24773494) · 本版本 DOI [10.5281/zenodo.24773494](https://doi.org/10.5281/zenodo.24773494) · 系列 DOI [10.5281/zenodo.24773493](https://doi.org/10.5281/zenodo.24773493)|
|元数据|署名 Liang, Jiacong，出版日期 2026-12-03，类型 Software，版本 v1.0.0，开放访问。软件及证明采用 MIT，论文及新绘图采用 CC BY 4.0。[许可范围](LICENSE-SCOPE.md)|
|下载文件|[中英文 PDF 与 SHA-256 附件](https://github.com/111jc/09-certified-vote-batching/releases/tag/v1.0.0) · [Zenodo 软件归档](https://zenodo.org/records/24773494#files)|

## 下载复核

从 GitHub 下载 Release 附件和标签源码 ZIP，从 Zenodo 下载本版本 ZIP。两个 ZIP 分别对照已审核标签的 [SHA-256 清单](https://github.com/111jc/09-certified-vote-batching/blob/v1.0.0/SHA256SUMS)，逐个核对 1,022 个清单文件及清单本身。全部通过。归档包括两份 PDF、两套 TeX 入口、共用 BibTeX 和图表数据、Lean 证明、真实采样日志及复现脚本。两个 PDF 附件各自与标签文件匹配。

- 发行清单 SHA-256 为 `1116a48b9c13967f3aa504d0359292f2fc53bfb39998fe94dbe2dd24c299fa76`。
- Zenodo ZIP SHA-256 为 `dab08a468cf3652c4e72565bbd9026ca141ff8325e403193c43fe0b63c24fbae`，同时与平台公布的 MD5 一致。其目录名末尾的 `dd706db` 对应附注标签对象。
- GitHub 标签源码 ZIP SHA-256 为 `3767ea9fca3823cd3ce478f7e092132fb777ccf9df5f7dd3397e547df8430ad5`。两个平台的打包路径不同，经解压逐文件校验后的发行内容相同。

在从 Zenodo 下载并解压的目录用全新 Python 3.13.13 环境运行 `python scripts/reproduce.py --lean`，通过 9 项测试、Lean 4.19.0 内核构建，并重建 36 个论文数据与结果文件。另在发布前的干净 Git 归档编译两份 IEEEtran PDF，生成字节与发行版一致。[研究终审](AUDIT.md) · [版面复核](paper/RENDER-CHECK.md)
