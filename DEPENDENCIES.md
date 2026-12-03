# 固定依赖和许可

|对象|版本或标识|许可与交付方式|
|---|---|---|
|原创 Python、Lean 证明、原 Markdown 研究记录、调度日志及汇总|本仓库 Git 提交和 SHA256SUMS|[MIT](LICENSE)|
|新版中英文 IEEE 格式研究报告及原创图|paper/en.tex、paper/zh.tex、article-common.tex 与对应 PDF|[CC BY 4.0](licenses/CC-BY-4.0.txt)，保留既有材料的原授权。[许可边界](LICENSE-SCOPE.md)|
|自建算术文字题、答案程序、划分|study/dataset.py 与清单中的算术表达式|原创部分随仓库以 MIT 提供。|
|GSM8K 数据|openai/grade-school-math 的 3101c7d5072418e28b9008a6636bde82a006892c|官方仓库采用 MIT，随所选题目保存原始版权声明。未附整个上游语料，可用获取脚本校验两份 JSONL。[原许可](licenses/GSM8K.txt) · [固定仓库](https://github.com/openai/grade-school-math/tree/3101c7d5072418e28b9008a6636bde82a006892c)|
|Qwen2.5-0.5B-Instruct-GGUF|官方修订 9217f5db79a29953eb74d5343926648285ec7e67，Q4_K_M，491,400,032 字节，SHA-256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db|权重采用 Apache-2.0。仓库提供下载验证脚本，权重只存入被忽略的本地缓存。[原许可](licenses/Qwen2.5-Apache-2.0.txt) · [模型卡](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)|
|llama.cpp|b6421，e68aa10d，官方 Windows x64 Vulkan ZIP 的 SHA-256 为 87f7f01c40502cce591a878cd62477f89d22628900ef35d98836dcfd008d1903|主项目 MIT。预编译包及包内第三方声明由脚本从上游取得，二进制留在缓存。[主项目许可](licenses/llama.cpp-MIT.txt) · [固定发布](https://github.com/ggml-org/llama.cpp/releases/tag/b6421)|
|CPython|3.13.13，标准库|实验、审计、制表均无额外 Python 包。解释器由运行者提供。|
|Lean / Lake|Lean 4.19.0，Lake 5.0.0-6caaee8|仅使用该工具链自带的 Std，无 mathlib 或其他包依赖。见 lean-toolchain、lake-manifest.json 和内核日志。[固定发布](https://github.com/leanprover/lean4/releases/tag/v4.19.0)|
|Windows GPU 计数器|Windows 11 10.0.26200，AMD 驱动 31.0.24031.5001|通过系统 PDH 读取 GPU Engine，Windows 与驱动由运行者提供。|

归档包含模型生成的短回答和 token ID。保留生成来源、上游问题出处和版权声明。原创 MIT 许可适用于贡献者拥有权利的部分。文献和其他作者代码以引用链接提供，实验使用独立实现。
