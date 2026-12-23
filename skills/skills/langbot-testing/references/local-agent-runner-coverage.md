# 本地 Runner 覆盖

判断外部 `langbot-team/LocalAgent` 插件是否仍表现得像旧内置 local-agent runner 时，使用此矩阵。

QA 目标为端到端行为。UI 用例证明 Host、SDK、Plugin Runtime 和 WebUI 协同工作。
对于难以通过实时 Provider 可靠触发的负面分支，仍需单元或组件测试。

## 代码路径依据

- `LangBot/src/langbot/pkg/agent/runner/context_builder.py` 从事件信封构建 Protocol v1 上下文：
  `ctx.input.text`、`ctx.input.contents`、附件、状态、资源及 Runtime 元数据。
- `LangBot/src/langbot/pkg/agent/runner/pipeline_adapter.py` 将仅 Pipeline 字段适配至
  `ctx.adapter.extra.prompt`、`ctx.adapter.extra.params` 及可选的 `ctx.bootstrap.messages`。
- `LangBot/src/langbot/pkg/agent/runner/resource_builder.py` 为当前运行授权模型、回退模型、重排序模型、工具及知识库。
- `LangBot/src/langbot/pkg/plugin/handler.py` 验证运行作用域内的模型/工具/重排序访问，
  并以当前 Query 调用 Host 模型 Provider 或工具管理器。
- `langbot-local-agent/components/runner/default.py` 选择流式或非流式执行、检索 RAG 上下文、
  构建消息、调用带回退的模型并运行工具循环。
- `langbot-local-agent/pkg/messages.py` 优先采用来自 `ctx.adapter.extra.prompt` 的 Host 有效提示词，
  仅将 `ctx.bootstrap.messages` 用作小型引导窗口，并在插入 RAG 上下文时保留结构化/多模态输入。

待办：将 `ctx.adapter.extra.prompt` 视为保持旧 local-agent 行为一致性的临时 Pipeline 桥接。
它不是 Chat 被替换后用户插件或 Host 钩子如何影响智能体行为的最终方案。

## 最小 UI 关卡

这些浏览器用例是 local-agent 迁移检查的最小关卡：

| 用例 | 覆盖路径 | 预期行为 |
| --- | --- | --- |
| `local-agent-basic-debug-chat` | 使用有效 Host 上下文调用流式 LLM | 机器人返回确定性的 `OK`；后端记录流式完成。 |
| `local-agent-model-fallback-before-first-chunk-debug-chat` | 流式提交前主模型/回退选择 | Provider 记录失败的主模型请求及成功的回退请求；Debug Chat 完成。 |
| `local-agent-streaming-post-commit-failure-debug-chat` | 流式提交后终结性 Provider 故障 | Provider 记录主模型错误事件，回退请求数量保持零，Debug Chat 报告受控失败。 |
| `local-agent-effective-prompt-debug-chat` | PromptPreProcessing 及经 `ctx.adapter.extra.prompt` 交接 Host 有效提示词 | 机器人从夹具提示探针返回 `PROMPT_PREPROCESS_OK`。 |
| `local-agent-context-compaction-debug-chat` | Runner 所有上下文预算及旧历史压缩 | 自动化临时缩小 runner 上下文窗口，发送多轮 Debug Chat 历史，机器人仍可恢复较早哨兵值。 |
| `local-agent-rag-debug-chat` | 知识库授权、检索及 RAG 提示词插入 | 机器人返回知识库哨兵值，而非通用答案。 |
| `mcp-stdio-tool-call` | MCP stdio 发现、工具详情、模型函数调用及工具执行 | 机器人返回 `qa_mcp_echo:<input>`，后端记录 MCP 工具调用。 |
| `local-agent-plugin-tool-call-debug-chat` | 插件工具发现、工具详情、模型函数调用及工具执行 | 机器人返回 `qa-plugin-smoke:<input>`，后端记录插件工具调用。 |
| `local-agent-tool-error-recovery-debug-chat` | 插件工具执行失败、面向模型的错误工具结果及最终恢复轮次 | 仅在模型看到工具错误结果后，机器人返回 `TOOL_ERROR_RECOVERY_FINAL...`。 |
| `local-agent-tool-loop-limit-debug-chat` | 重复插件工具请求及最大工具迭代限制实施 | 机器人返回 Runner 限制消息，而非无限循环。 |
| `local-agent-combo-rag-compaction-tool-debug-chat` | 同一 Debug Chat 运行中 RAG、压缩历史及插件工具执行 | 机器人返回 `COMBO_FINAL`，同时包含压缩历史哨兵、知识库哨兵及插件工具结果。 |
| `local-agent-multitool-rag-compaction-debug-chat` | 同一 Debug Chat 运行中 RAG、压缩历史及重复串行插件工具循环轮次 | 机器人返回 `MULTITOOL_COMBO_FINAL`，同时包含压缩历史哨兵、知识库哨兵及两个插件工具结果。 |
| `local-agent-parallel-tools-rag-compaction-debug-chat` | RAG、压缩历史及同一模型轮次发出的两次插件工具调用 | 机器人返回 `PARALLEL_COMBO_FINAL`，同时包含压缩历史哨兵、知识库哨兵及两个插件工具结果。 |
| `local-agent-steering-debug-chat` | Host 引导领取、轮次边界的 runner 拉取，以及活跃工具循环期间后续消息注入 | 两条用户消息产生一条含引导哨兵的助手回复。 |
| `local-agent-multimodal-debug-chat` | 图片上传、结构化输入内容及多模态 runner 消费 | UI 显示上传图片，机器人返回 `IMAGE_OK`；后端接收图片输入。 |
| `local-agent-rag-multimodal-debug-chat` | 存在结构化图片输入时插入 RAG | UI 显示上传图片，机器人返回知识库哨兵，后端记录同一请求含 `[Image]`。 |
| `local-agent-nonstreaming-debug-chat` | Debug Chat 非流式 UI 投递路径 | Debug Chat 流式开关关闭时，机器人返回 `NONSTREAM_OK`；runner 内部 `invoke_llm` 模式由使用 `runtime_metadata.streaming_supported=false` 的 local-agent 组件测试覆盖。 |
| `local-agent-complex-coding-task-debug-chat` | 持续原生工具规划、多文件编辑、迭代测试恢复及制品生成 | 仅在 Host 验证重新运行 12 项测试、验收及受保护文件检查后，机器人返回完成哨兵。 |

## 完整覆盖矩阵

| 领域 | 如何覆盖 | 通过信号 |
| --- | --- | --- |
| 有效提示词 | 使用 `qa-plugin-smoke` 提示词探针并发送 `qa-effective-prompt`。 | 回答遵循 `query.prompt.messages` 并返回 `PROMPT_PREPROCESS_OK`；存在 Host 提示词时不使用插件局部回退配置提示词。 |
| 当前文本输入 | 发送确定性纯文本 Debug Chat 提示词。 | `ctx.input.text` 成为用户文本，机器人回答文本请求。 |
| 结构化输入内容 | 在 Debug Chat 上传带文本的图片。 | 用户消息显示图片；后端日志或请求载荷包含图片内容；模型可确认它。 |
| 多模态加 RAG | 运行 `local-agent-rag-multimodal-debug-chat`。 | RAG 哨兵仍可检索，图片未从用户消息丢弃；模型消息内准确的图片保留由单元测试覆盖。 |
| 历史及上下文压缩 | 使用较小临时 `context-window-tokens` 预算运行 `local-agent-context-compaction-debug-chat`。 | Runner 将较早历史压缩到 `<conversation_summary>`，最终回答仍从压缩上下文恢复旧哨兵。 |
| 流式模型调用 | 启用 Debug Chat 流式处理并请求 `OK`。 | UI 接收增量机器人输出，后端记录流式完成。 |
| 非流式 UI 投递 | 禁用 Debug Chat 流式处理。 | UI 接收最终机器人消息，无前端流式错误。 |
| 非流式模型调用 | 使用 `runtime_metadata.streaming_supported=false` 的 local-agent 组件测试，或不支持流式处理的 Host 适配器。 | Runner 调用 `invoke_llm` 而非 `invoke_llm_stream`，并发出 `message.completed`。 |
| 首分块前模型回退 | 运行 `local-agent-model-fallback-before-first-chunk-debug-chat`。 | Provider 记录失败主模型及成功回退模型的请求，最终用户请求成功。 |
| 流式提交后失败 | 运行 `local-agent-streaming-post-commit-failure-debug-chat`。 | Provider 记录内容输出后的错误事件，Runner 报告终结性失败，回退请求数量保持零。 |
| 无授权模型 | 清除模型配置或配置不在运行资源内的模型。 | Runner 返回 `runner.no_model`，不调用未授权模型。 |
| MCP 工具调用 | 使用 `qa-local-stdio` 和 `qa_mcp_echo`。 | 机器人返回准确的 `qa_mcp_echo:<input>` 结果；`/api/v1/tools` 包含 `qa_mcp_echo`。 |
| 插件工具调用 | 安装暴露确定性工具的夹具插件并绑定至流水线。 | Runner 列出插件工具，并可通过与 MCP 工具相同的工具循环调用它。 |
| 重复工具循环 | 使用足以允许两次串行调用的 `max-tool-iterations` 运行 `local-agent-multitool-rag-compaction-debug-chat`。 | Runner 两次调用 `qa_plugin_echo`，最终答案含两个不同工具结果、RAG 及压缩历史。 |
| 并行工具批次 | 使用 `tool-execution-mode: parallel` 运行 `local-agent-parallel-tools-rag-compaction-debug-chat`。 | Runner 执行同一轮两次 `qa_plugin_echo` 调用，最终答案含两个结果、RAG 及压缩历史。 |
| 工具迭代限制 | 使用 `max-tool-iterations: 2` 和持续请求工具的假 Provider 运行 `local-agent-tool-loop-limit-debug-chat`。 | Runner 停止并返回 `Tool call iteration limit reached...`；不会无限调用工具。 |
| 运行引导 | 使用 `local-agent-steering-debug-chat` 及夹具 `qa_plugin_sleep` 工具。 | sleep 工具保持运行活跃期间发送的后续消息被领取至同一运行：两条用户消息，一条助手回复，包含哨兵。 |
| 工具错误 | 运行 `local-agent-tool-error-recovery-debug-chat` 测试插件工具执行错误；未授权工具分支保留于单元/组件测试。 | 模型收到 `Error:` 工具结果并返回恢复哨兵；组件测试仍阻止未授权调用。 |
| 工具迭代限制 | 使用持续请求更多工具调用的受控模型/工具夹具。 | Runner 在配置限制处停止并返回 `runner.tool_loop_limit`。 |
| 知识检索 | 绑定包含唯一哨兵的知识库。 | 机器人返回哨兵，后端记录 LangRAG 检索。 |
| 旧版 `knowledge-base` 配置 | 加载使用旧单知识库字段的流水线配置。 | Runner 仍从知识库检索。 |
| 重排序 | 使用正常工作的重排序 Provider 配置 `rerank-model` 和 `rerank-top-k`。 | 检索顺序遵循重排序输出；未授权或失败的重排序回退至原检索顺序。 |
| 移除思考 | 在发出思考标签的模型上启用输出 `remove-think`。 | 流式及非流式路径上的最终可见输出均省略思考内容。 |
| 模型额外参数 | 配置 Provider/模型额外参数并运行 Debug Chat。 | Host 在调用 Provider 前合并持久化模型额外参数。 |
| Query 感知工具 | 调用需要当前 Query/会话上下文的工具。 | 工具接收活跃 Query，并表现得与内置 runner 下相同。 |
| 参数过滤 | 运行前添加公开及类似秘密的变量。 | 公开参数对 runner 可见；`_internal`、token、key、password 及 credential 字段被过滤。 |
| 行为主体/会话上下文 | 经 Debug Chat 及至少一种平台适配器路径运行。 | `conversation`、`actor`、`subject` 及状态作用域包含当前 launcher 和发送者的稳定 ID。 |

## 报告规则

报告 local-agent QA 结果时，区分以下类别：

- `Passed by UI`：通过浏览器可见行为及后端/网络证据验证路径。
- `Covered by unit/component tests`：路径在测试中具有确定性，但不适合作为实时 UI 用例。
- `Not covered`：路径仍需夹具或 Provider 设置。
- `Environment issue`：Runner 路径之外的 Provider 渠道、代理、OAuth 或外部市场/网络问题。

不要仅根据一次文本 Debug Chat 回复将整个 runner 标为健康。
