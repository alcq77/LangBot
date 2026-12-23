# AgenticRAG

AgenticRAG 将当前流水线配置的知识库作为 LLM 工具暴露，使智能体可以检查可用知识库并按需检索相关片段。

## 功能

- 提供单一工具 `query_knowledge`。
- 支持三种操作：
  - `list`：列出当前流水线可用的知识库。
  - `query`：从一个或多个选定知识库检索相关文档。
  - `read`：读取选定知识库中文档的相邻源段落或一页内容。
- 以 JSON 返回检索结果，便于智能体继续推理。

对于 `query` 返回的命中项，调用 `read`，以其 `metadata.knowledge_base_id`
作为 `kb_id`，以其 `id` 作为 `chunk_id`。
可选 `window` 指定两侧各最多三个相邻源段落。
或者，将 `metadata.document_id`（或 `metadata.file_id`）作为 `document_id`，
并沿 `next_offset` 继续读取，直至其为空。
超过 4,096 字符的段落包含 `next_text_offset`，可结合其 `chunk_id` 和 `window: 0` 继续读取。
有序读取使用 Core 段落存储。旧版集合及外部引擎仍支持原有查询路径。

## 总体设计

AgenticRAG 特意不作为新的 RAG 后端。它是一个控制层插件，改变**由谁决定何时检索**。

AgenticRAG 不再由 runner 在模型回答前始终自动注入知识，而是将检索移入智能体循环：

- 模型首先决定是否需要检索。
- 模型可以检查可用知识库。
- 模型可以选择一个知识库或并行查询多个知识库。
- 只有模型明确请求时才发生检索。

该设计旨在解决特定问题：朴素的持续开启检索虽然简单，
却会在许多轮次引入噪声、浪费上下文，并混入不相关片段。

## 设计

该插件特意保持轻量。不实现新的 RAG 后端，而是封装 LangBot 内置的查询作用域知识检索 API：

- `list_pipeline_knowledge_bases()`：枚举当前查询可见的知识库。
- `retrieve_knowledge()`：从一个或多个选定知识库检索 top-k 条目。

工具被调用时，Runtime 注入 `query_id`，随后将其存入 `QueryBasedAPIProxy`。
因此工具代码只需传递业务参数，例如 `kb_id` 或 `kb_ids`、`query_text` 和 `top_k`。

尽管底层 Runtime 可以支持元数据过滤，当前智能体工具流程中此插件不将原始过滤条件暴露给智能体。
不同知识引擎和向量后端可能使用不同元数据字段、值格式及过滤语义，
且智能体目前无法获得这些字段的可靠模式定义。

未来版本可能在生态具有更统一的方式描述各知识库可过滤字段及操作符后，暴露元数据过滤。

## 工作原理

AgenticRAG 请求主要分为四个阶段：

### 1. 为当前轮次选择检索方式

在 `PromptPreProcessing` 期间，Core 检查当前模型是否支持工具调用，以及流水线是否提供 `query_knowledge`。
若已选定知识库且两项检查均确认，AgenticRAG 将跳过当前轮次的自动搜索。
工具仍可列出、搜索及读取选定知识库。

若任意检查失败或旧版 Core 未提供可用性信号，自动搜索保持开启。

### 2. 在系统提示词中注入检索策略

同时，AgenticRAG 注入额外系统提示词，告诉模型：

- 配置的知识库是范围内事实的首要权威来源；
- 没有自动检索回退；
- 对事实、政策、流程、产品及领域专属问题，应优先使用 `query_knowledge`。

这是因为单靠工具描述往往不足以可靠地改变模型行为。

### 3. 让模型检查并查询知识库

随后智能体可以分步使用 `query_knowledge`：

- `action="list"` 查看可用知识库。
- `action="query"` 搜索一个知识库或并行搜索多个知识库。

单知识库检索优先使用参数 `kb_id`。
多知识库检索使用 `kb_ids`。

### 4. 以结构化 JSON 返回检索结果

工具合并结果，标注 `knowledge_base_id` 并返回 JSON，使模型可继续推理、使用工具或给出最终回答。

## 检索行为

在工具模式中，模型决定何时调用 `query_knowledge`。
若跳过调用，流水线不会向该轮次添加知识段落。

这减少了无条件检索的噪声，但也意味着提示词很重要。因此当前实现同时使用**两种**提示：

- `query_knowledge` 上的工具提示词。
- `PromptPreProcessing` 期间注入的系统提示词。

两者共同推动模型在事实、政策、流程、产品及其他领域专属问题中进行检索。

## 设计原因

此插件针对特定取舍进行优化：

- 保留 LangBot 已有知识库和检索基础设施。
- 移除不必要的持续开启检索。
- 让模型明确决定是否检索。
- 检索行为仍限制在当前流水线内。

与朴素 RAG 相比，该设计提供：

- 不需要知识库访问的轮次包含更少不相关上下文。
- 更好地控制查询哪个知识库。
- 为迭代检索、重新查询及多知识库推理留出空间。

缺点也真实存在：若模型从不调用工具，则不会出现知识库内容。
因此插件明确添加面向检索的提示词，而不是假设模型自然会足够频繁地选择检索。

## 安全边界

此工具限定在当前流水线范围内。

- LangBot Runtime 在执行检索前还会验证所请求的 `kb_id` 属于当前流水线。

这意味着单凭提示词注入不应使智能体能够查询流水线配置之外的任意知识库。

## 使用方法

1. 安装并启用插件。
2. 在当前流水线的本地智能体设置中配置一个或多个知识库。
3. 让智能体调用 `query_knowledge`：
   - 先用 `action="list"` 检查可用知识库。
   - 再调用 `action="query"`，一个知识库使用 `kb_id`，并行查询多个知识库使用 `kb_ids`。
   - 提供 `query_text`，并可选提供 `top_k` 控制合并结果数量。

## 参数

对于 `action="query"`，工具当前接受：

- `kb_id`：单知识库检索的目标知识库 UUID；恰好查询一个知识库时优先使用。
- `kb_ids`：并行多知识库检索的可选目标知识库 UUID 数组；仅查询多个知识库时使用。
- `query_text`：检索查询文本。
- `top_k`：可选正整数，默认 `5`，应用于合并结果集。

若一个知识库查询失败而其他成功，工具返回包含 `results` 和 `failed_kbs` 的 JSON 对象，
使智能体可继续使用部分结果。

## 典型流程

1. 智能体列出可用知识库。
2. 智能体根据名称和说明选择一个或少量知识库。
3. 智能体提交有针对性的检索查询。
4. 智能体使用返回的片段回答问题或继续使用工具。

## 提示词意图

提示层旨在向模型传达两点：

- 这些知识库是范围内信息的权威来源。
- 在工具模式中，只有调用 `query_knowledge` 才会检索段落。

缺少该指导时，LLM 可能过于信任预训练知识而很少使用检索。
因此当前实现在系统提示词和工具提示词两层强化同一策略。

## 日志

插件现在在工具执行时发出日志，使您能够观察 LLM 实际使用 AgenticRAG 的方式。

可看到以下日志：

- 工具调用开始，包括 `query_id`、`action` 和参数键。
- 知识库列出开始/结束及可见知识库数量。
- 检索开始，包括选定知识库、`top_k` 和缩短的 `query_text` 预览。
- 每个知识库的检索开始/成功/失败。
- 最终检索摘要，包括合并结果数、失败知识库数及返回结果数。

典型日志消息如下：

```text
[AgenticRAG] tool call started: query_id=123 action=query params_keys=['action', 'kb_id', 'query_text', 'top_k']
[AgenticRAG] retrieval requested: query_id=123 kb_ids=['kb-1'] kb_count=1 top_k=5 query='what is the refund policy'
[AgenticRAG] querying knowledge base: query_id=123 kb_id=kb-1 top_k=5
[AgenticRAG] knowledge base query succeeded: query_id=123 kb_id=kb-1 result_count=4
[AgenticRAG] retrieval completed: query_id=123 merged_results=4 failed_kbs=0
```
