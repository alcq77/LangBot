# LangRAG

LangBot 的 RAG（检索增强生成）引擎插件。

源码：[KnowledgeEngine/LangRAG](https://github.com/langbot-app/LangBot/tree/master/plugins/KnowledgeEngine/LangRAG)。
以下命令从此插件目录运行。

在支持纯文本知识库的 Core 版本上，创建知识库时留空嵌入模型即可不借助向量数据库搜索文档。
已有向量知识库保留其模型及存储设置。

## 特性

- **外部解析器集成**：优先使用 GeneralParsers 等 Parser 插件预解析的内容，包括结构化章节及文档元数据。
- **内部解析回退**：未配置外部解析器时，使用内置解析器回退。
- **多种索引策略**：扁平分块、父子分块、LLM 生成问答对。
- **灵活检索**：向量、全文或混合搜索。
- **查询改写**：关键词扩展、HyDE、Multi-Query 及 Step-Back。
- **可配置分块**：使用自定义分块大小及重叠量递归切分字符。
- **章节感知分块**：存在结构化章节时，分块保留标题、页信息及表格边界。
- **上下文扩展**：可选附加每个命中项周围的相邻片段，丰富检索上下文。
- **文档管理**：按文档删除已索引分块。

## 架构

```
┌─────────────────────────────────┐
│         LangBot Core            │
│  (Text index / Vector store)    │
└──────────┬──────────────────────┘
           │ RPC (IPC)
┌──────────▼──────────────────────┐
│          LangRAG                │
│  ┌───────────────────────────┐  │
│  │    Knowledge Engine       │  │
│  │  Parse → Chunk → [Embed] │  │
│  │      → Store / Search    │  │
│  └───────────────────────────┘  │
└─────────────────────────────────┘
```

## 摄入流程

LangRAG 现优先使用 LangBot Host 提供的解析器输出：

1. LangBot 读取已上传文件。
2. GeneralParsers 等 Parser 插件提取 `text`、`sections` 及 `metadata`。
3. LangRAG 直接摄入该结构化结果。
4. 若无解析器输出，则 LangRAG 回退至内部解析器。
5. 选定索引策略构建分块 / 问答对。
6. Host 在 SQLite 或 PostgreSQL 中索引文本。启用向量索引时，还存储嵌入。

因此 LangRAG 与外部解析器插件配合时效果最佳。

解析后输入准入上限为 **4 MiB UTF-8 字节**（含边界）：扁平文本及全部章节聚合内容均必须独立符合预算。
这两种替代表示不相加。
对 `chunk`、`parent_child` 和 `qa`，该检查在解析后，
任何策略分块/卸载、LLM、嵌入或向量工作之前运行。
超预算摄入返回失败结果，不处理部分章节。
这是输入内容限制，不是对生成问答、元数据或总运行时内存的约束。

## 文档删除

仅当 Host `vector_delete` 返回非负整数数量时，才确认删除成功。
零是成功的空操作：文档可能没有分块，或其向量已在某次失败 Host 文件记录提交前删除。
错误、缺少确认和格式错误的数量会传播到 Host。
对于旧版原位写入，这会阻止进一步变更直至对账。
对于具有文档修订的 Host，每个暂存索引有独立标识。
一个修订的写入失败不会阻塞无关文档。

## 配置

### 创建知识库

| 参数 | 说明 | 默认值 |
|-----------|-------------|---------|
| `embedding_model_uuid` | 向量索引可选嵌入模型 | 全文搜索时为空 |
| `index_type` | 分块策略（`chunk`、`parent_child` 或 `qa`） | `chunk` |
| `chunk_size` | 每分块字符数 | 512 |
| `overlap` | 分块间重叠量 | 50 |
| `parent_chunk_size` | 父分块大小（仅 parent_child） | 2048 |
| `child_chunk_size` | 子分块大小（仅 parent_child） | 256 |
| `qa_llm_model_uuid` | 生成问答的 LLM（仅 qa） | - |
| `questions_per_chunk` | 每分块生成的问题数（仅 qa） | 1 |

### 检索

| 参数 | 说明 | 默认值 |
|-----------|-------------|---------|
| `top_k` | 返回结果数量 | 5 |
| `search_type` | 搜索模式（`full_text`、`vector`、`hybrid`、`auto`） | 无模型时 `full_text`，在新 UI 启用向量时为 `hybrid`，无已保存模式的旧向量知识库为 `vector` |
| `query_rewrite` | 改写策略（`off`、`keywords`、`hyde`、`multi_query` 或 `step_back`） | `off` |
| `rewrite_llm_model_uuid` | 用于查询改写的 LLM（启用改写时） | - |
| `rerank` | 重排序策略：`off`、`rerank_model` 或 `llm` | `off` |
| `rerank_model_uuid` | 用于候选重排序的 LangBot 重排序模型 | - |
| `rerank_llm_model_uuid` | 用于重排序的 LLM（旧版 LLM 模式） | - |
| `context_window` | 在每个命中项周围附加的相邻分块数量 | 0 |

## 索引策略

以下所有策略均可直接使用文本索引。
对分块、问题或改写查询进行嵌入需要配置嵌入模型。

- **chunk**：默认扁平分块。将文档拆为固定大小分块并直接嵌入每块。
  有解析器章节时，逐章节创建分块，而非扁平化整个文档。
- **parent_child**：两级分块。先拆为大父分块，再拆为较小子分块。
  嵌入子分块，但返回父文本以提供更丰富上下文。
  有解析器章节时，以章节为自然父边界。
- **qa**：LLM 生成问答对。将文本分块，用 LLM 为每块生成问答对并嵌入问题。
  有解析器章节时，问答生成也具备章节感知。

## 查询改写

- **keywords**：选择 **LLM 关键词扩展**及改写模型。
  LangRAG 向一次全文或混合搜索添加最多六个词项。
  若模型不可用或未返回有用词项，则搜索原始问题。混合搜索始终嵌入原始问题。
- **hyde**：假设文档嵌入。生成查询的假设答案，随后嵌入该答案用于检索。
- **multi_query**：生成 3 个查询变体，分别搜索并按分数合并结果。
- **step_back**：生成更抽象的问题，使用原始和抽象查询进行搜索。

## 与 GeneralParsers 配合

GeneralParsers 目前是 LangRAG 推荐的解析器，因为它可提供：

- 更干净的 PDF 提取
- 结构化章节
- 保留表格的文本
- 文档级元数据
- 可选 OCR 及通过视觉模型生成的图片描述

LangRAG 摄入时直接消费这些解析器输出，通常相较回退解析器能产生更好的分块及检索质量。

## 可观测性页面

在**可观测性**页面选择已记录活动的知识库，包括旧版向量知识库。
这会过滤视图而不改变检索设置。
默认视图覆盖当前知识库。
选择**全部记录**以包含已删除知识库的留存事件。
每次检索显示 LangRAG 请求的搜索模式（全文、向量或混合）、结果数、耗时及任何失败原因。
仅当执行嵌入步骤时显示嵌入耗时。

若自动搜索从混合回退至向量，则两次尝试分别记录计时。
零结果率仅覆盖已完成搜索。时间选择器应用于窗口表格。
清除历史需要在**全部记录**中确认，并清除所有留存事件。
Page API 要求为 `/clear` 显式指定 `{"scope":"all"}`。

### 摄入、删除及检索诊断

- 1m / 5m / 1h 操作窗口、速率、错误率和零结果率。
- 延迟均值及 p50 / p95 / p99 / 最大值。
- 文档解析、分块、索引、搜索、重排序及上下文扩展各阶段计时。
- 检索质量信号，例如零结果率、Top-K 填充率、引用覆盖率、重排序使用率及过滤查询率。
- 高错误率、检索零结果、高 p95 延迟及持久化问题的活跃告警。
- 注重隐私的事件数据：不存储查询文本；尽可能用哈希表示查询、文档及集合标识符。

零结果率仅统计已完成搜索。
当过去五分钟完成至少五次搜索时，20% 零结果率触发警告，50% 触发严重告警。
失败搜索计入错误率。

LangRAG 将诊断保存至 SDK 安装作用域存储。
在支持的 Runtime 上批量写入检索事件。
打开诊断页面刷新待处理条目。
重启或禁用插件可能丢失最后未保存的一批。
历史限制为 100 个事件及 192 KiB，仅供诊断。
此版本不加载旧本地 JSONL 历史，也不遵守 `LANGRAG_OBSERVABILITY_DIR`。
知识文档及向量不受影响。

Page 后端还通过 LangBot Page API 暴露 `/snapshot`、`/export`、`/clear` 和 `/metrics`。
`/metrics` 返回 Prometheus 文本格式，便于将数据桥接至外部监控栈。

## 开发

```bash
pip install -r requirements.txt
cp .env.example .env
```

在 `.env` 中配置 `DEBUG_RUNTIME_WS_URL` 和 `PLUGIN_DEBUG_KEY`，然后用 IDE 调试器启动。

### 测试

```bash
python3 -m unittest discover -s tests
```

### 离线基准测试

```bash
python3 -m benchmarks.run
```

基准数据集、实验配置、确定性本地适配器及指标代码存放于 `benchmarks/`。
运行在 `benchmarks/runs/` 下写出可追溯的 `results.json` 文件。

解析器集成可与此仓库内的 `misc/GeneralParsers` 进行基准比较：

```bash
python3 -m benchmarks.run \
  --dataset benchmarks/datasets/parser_compare_zh.json \
  --config benchmarks/configs/parser_compare.json
```

还提供难度更高的多跳检索用例：

```bash
python3 -m benchmarks.run \
  --dataset benchmarks/datasets/hard_multihop_zh.json \
  --config benchmarks/configs/hard_retrieval.json
```

## 链接

- [LangBot 文档](https://langbot.app/docs/)

## 贡献

欢迎贡献！您可以：

- 提交故障或功能请求 Issue。
- Fork 仓库并提交 Pull Request。
- 改进文档或添加示例。
- 分享想法和反馈。

觉得有用的话，欢迎为仓库点 Star！

## Runtime 部署位置

此版本仍为独占部署。SDK 0.7.4 共享单例部署要求签名的 `stateless-v1` 组件模型，
而不仅是 `shared-runtime-v1`。
已有逐安装变更状态及取消模型尚未通过该契约。
参见[审计](../SHARED_RUNTIME.md)。
