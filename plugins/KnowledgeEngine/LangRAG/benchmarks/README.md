# LangRAG 离线基准

本目录包含可复现的 LangRAG 检索基准测试工具。
不启动 LangBot，也不需要外部模型服务。

## 用途

这些基准旨在通过受控、可重复的比较帮助迭代 LangRAG。
用于检查代码或配置变更是否在相同数据集及运行时条件下改善检索行为。

尤其适用于：

- 发布前发现检索回归
- 比较分块、父子块、QA 索引、改写、重排序及混合设置
- 比较 LangRAG 兜底解析器与外部 GeneralParsers 插件
- 揭示多跳失败，即只检索到一份相关文档而未找到所有必需证据
- 跟踪成本及性能指标，如文本块数、向量数、嵌入调用、LLM 调用及延迟

并不旨在生成绝对的生产质量分数。
真实部署质量仍取决于实际嵌入模型、向量存储、解析器配置、文档语料及用户查询分布。
生产决策时，应使用具代表性的数据及真实服务商技术栈运行相同基准形态。

## 运行

```bash
python3 -m benchmarks.run
```

默认运行使用：

- 数据集：`benchmarks/datasets/mini_zh.json`
- 配置：`benchmarks/configs/local_retrieval.json`
- 输出：`benchmarks/runs/<run_id>/results.json`

可以固定运行 ID 进行精确比较：

```bash
python3 -m benchmarks.run --run-id local-dev
```

比较 LangRAG 兜底解析器与外部 GeneralParsers 插件：

```bash
python3 -m benchmarks.run \
  --dataset benchmarks/datasets/parser_compare_zh.json \
  --config benchmarks/configs/parser_compare.json \
  --run-id parser-compare-local
```

解析器目录默认为本仓库中的 `misc/GeneralParsers`。可通过
`--parser-repo /path/to/GeneralParsers` 或环境变量 `LANGBOT_PARSER_REPO` 覆盖。

随附解析器比较数据集使用原始 HTML，因此可以在最小 Python 环境下运行。
待具备解析器依赖及有代表性的文件后，可将 PDF、DOCX、Markdown 与视觉/OCR 解析器基准作为独立数据集加入。

运行难度较高的多跳/干扰项检索集：

```bash
python3 -m benchmarks.run \
  --dataset benchmarks/datasets/hard_multihop_zh.json \
  --config benchmarks/configs/hard_retrieval.json \
  --run-id hard-local
```

## 测量内容

运行器评估文档级检索质量：

- `hit@k`：前 `k` 项是否出现任意相关文档
- `all_relevant@k`：前 `k` 项是否出现所有相关文档
- `precision@k`：检索到的相关文档数除以 `k`
- `recall@k`：检索到的相关文档数除以所有相关文档数
- `mrr@k`：第一份相关文档的排名倒数
- `ndcg@k`：二元相关性排名质量

解析器比较数据集还可包含 `relevant_headings`，从而启用
`heading_hit@k` 衡量检索到的文本块是否携带预期章节标题元数据。

还记录运行计数：

- 已创建文本块
- 已存储向量
- 带有 `heading_path` 的向量
- 已解析章节数
- 嵌入调用
- LLM 调用
- 解析器耗时
- 摄取及检索墙钟秒数

## 可复现性

`benchmarks/local_runtime.py` 中的本地运行时提供确定性 Host 能力替代：

- 散列向量嵌入
- 内存向量/全文/混合搜索
- 用于 QA、查询改写及重排序的简单确定性 LLM 响应

每份 `results.json` 包含：

- 数据集路径及 SHA-256
- 配置路径及 SHA-256
- Git 提交及工作树脏标记
- Python 及平台信息
- 每查询检索文档顺序及指标

如此无需依赖 LangBot、向量数据库或远程 LLM/服务商状态即可比较运行。

## 真实性

测试工具执行 LangRAG 真实摄取及检索代码，包括选定的分块/索引/改写/重排序路径。
Host 侧有意通过确定性本地适配器模拟，因此这些结果最适合作为回归及相对比较信号。
不能替代采用实际嵌入模型、向量数据库、解析器配置及代表性用户查询的生产评估。

## 高难度数据集设计

`benchmarks/datasets/hard_multihop_zh.json` 遵循 HotpotQA、BEIR、MIRACL 等多跳及异构信息检索数据集的常见基准模式：
问题可能需要两份支持文档，包含比较/约束措辞，并混有近似重复干扰项。
对于这些用例，`all_relevant@k` 比 `hit@k` 更具参考价值，因为只检索到两份标准文档中的一份不足以支撑下游回答。

## 比较真实全文、扩展全文及混合检索 <a id="compare-live-full-text-expanded-and-hybrid-retrieval"></a>

`benchmarks.compare_live` 使用当前检出版本的 12 页中文用户手册。
答案键包含 11 个可答问题（5 个术语问题、5 个口语问题及 1 个需要两个文档的问题）及 1 个手册无法回答的问题。
每个事实均有可接受的答案拼写、一份源文档及一段或多段证据。源页面改变时审核这些标签。

使用**一次性 Workspace**，其中包含候选 Core、LangRAG、已启用的向量后端、已配置的改写 LLM 及嵌入模型。
从插件目录使用包含 `httpx` 的 Core 环境运行。
运行器创建两个知识库，通过 Artifact API 上传已发布手册页面，等待索引并在退出时删除临时知识库。
它将每个问题与检索到的公开段落发送至指定 OpenAI 兼容回答端点。

```bash
cd plugins/KnowledgeEngine/LangRAG
# Set LANGBOT_BENCH_KEY to a workspace API key with resource.view and resource.manage.
# If required, set LANGBOT_BENCH_ANSWER_KEY separately for the answer endpoint.
../../../.venv/bin/python -m benchmarks.compare_live live \
  --core-url http://127.0.0.1:5300 \
  --rewrite-model "$REWRITE_MODEL_UUID" --embedding-model "$EMBEDDING_MODEL_UUID" \
  --answer-url http://127.0.0.1:8000/v1 --answer-model "$ANSWER_MODEL_NAME" \
  --output /tmp/langrag-manual-result
```

每次运行使用新输出目录。全部实验组共享 420 字符文本块及 60 字符重叠。
两组全文检索使用相同知识库，一组 `query_rewrite=off`（默认），另一组为 `keywords`。
混合组使用已配置嵌入及相同源文件。
检查 LangRAG 插件日志中已接受的扩展及回退，并记录服务商实际模型名称和修订版。
仅有效 UUID 不能证明模型已回答。

对每个查询，运行器获取最多五个**文本块**。
在**去重后的文档顺序**上计算召回率及 MRR，然后将返回的块文本与编号来源标签及各组相同提示词交给回答模型。
标准事实不提供给模型。同一问题的相同回答提示词复用相同预测。
`answer_correct` 要求所有预期答案 token 及足够充分的回答。
`grounded_correct` 还要求每个事实均在引用的标准文档中有匹配的事实段落。
无法回答的问题单独评估拒答。这些是严格的小样本事实及引用检查。
变更默认设置前，检查每问题预测有无矛盾、等价措辞及无依据额外主张。

统一将更新后的证据评分规则应用到已保存预测：

```bash
../../../.venv/bin/python -m benchmarks.compare_live rescore \
  /tmp/langrag-manual-result/results.json /tmp/langrag-manual-result/rescored.json
```

[中文手册对比](manual-zh-results.md) 记录已评估模型、每模式分数及观察到的漏检。
