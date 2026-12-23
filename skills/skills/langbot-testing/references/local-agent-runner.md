# Local Runner

通过 WebUI 验证插件化 `langbot-team/LocalAgent` Runner 时使用本参考文档。

目标是与旧版内置 Local Agent Runner 行为一致。代码无须完全一样，但可见行为应相同：生效提示词、当前输入、历史、模型选择与兜底、工具调用、知识检索、多模态输入、流式与非流式输出均须经过宿主与 SDK 到达 Runner。

逐路径覆盖参见 [Local Runner 覆盖范围](local-agent-runner-coverage.md)。

## 主要界面

- 打开 `LANGBOT_FRONTEND_URL`。
- 进入 `Processors`。
- 打开目标流水线。
- 在 `Configuration > AI` 中选择 Runner `Default`。
- 配置：
  - `Model`：已知可正常响应调试聊天的 LLM 模型。
  - `Knowledge Bases`：只在验证 RAG 行为时添加。
  - `Rerank Model`：保持为 `None`，除非用例明确测试重排序。
- 使用调试聊天前保存 Chat。

## 调试聊天检查

使用 `Debug Chat` 作为主要 Local Agent 验证路径。

基础 Runner 检查发送确定性提示词，例如：

```text
请只回复 OK，用于前端调试测试。
```

RAG 检查绑定包含唯一哨兵的知识库，并询问该哨兵。

工具检查确保目标工具在 `/api/v1/tools` 中可见，再要求 Runner 使用确定性输入调用。
避免同时使用具有相同可见工具名称的测试数据。当前 MCP 测试数据使用 `qa_mcp_echo`，插件测试数据使用 `qa_plugin_echo`，以便无歧义地检查 Runner。
如果 MCP 用例中的运行返回 `qa-plugin-smoke:<input>`，意味着调用了插件工具或过期注册，而非 MCP 工具。
如果直接 MCP 测试数据检查通过，但 `/api/v1/tools` 仍显示旧 MCP 名称，则执行 `node scripts/e2e/mcp-stdio-register.mjs` 刷新 `qa-local-stdio`，再重跑调试聊天。

多模态检查上传小图片并要求确定性确认。优先使用随附的 64x64 红色方块测试图片，而非 1x1 图片，因为部分模型服务商在到达 Runner 路径前拒绝微小图片。

针对持续 Agent 行为，运行 `local-agent-complex-coding-task-debug-chat`。它在隔离 Box Workspace 中给 Runner 一个完整任务，要求检查失败的多文件项目、迭代产品代码修复、重跑测试及生成可由 Host 验证的制品。此用例保持正常上下文预算；不属于上下文压缩或服务商并发探测。

调试聊天非流式交付检查在发送提示前关闭调试聊天流式开关，验证 UI/适配器交付路径。Runner 内部非流式模型调用由设置 `runtime_metadata.streaming_supported=false` 的组件测试覆盖。

## 超时及工具回归检查

验证 Runner 超时或 SDK 截止时间变更时，确认 `Configuration > AI` 渲染 Runner 超时字段，且保存的值确为运行上下文使用的值。除非流水线覆盖，否则 Local Agent 默认超时预期为 `300` 秒。

将基础调试聊天运行与确定性插件工具调用（如 `qa_plugin_echo`）配对，然后关联浏览器响应及后端日志。健康运行显示工具调用开始及结束，且针对同一请求不出现 `runner.timeout`、`Action ... timed out`、`All models failed`、`Traceback` 或意外的 `ERROR` 日志行。

## 最低回归门禁

在认定插件化 Local Agent 行为正常之前运行以下用例：

- `local-agent-basic-debug-chat`：基础流式模型调用。
- `local-agent-model-fallback-before-first-chunk-debug-chat`：首个可见数据块前主模型失败，切换至配置的备用模型。
- `local-agent-streaming-post-commit-failure-debug-chat`：已提交内容块后发生服务商错误，终止运行且不调用备用模型。
- `local-agent-effective-prompt-debug-chat`：PromptPreProcessing 之后 Host 的生效提示词到达 Runner。
- `local-agent-rag-debug-chat`：LangRAG 检索到达 Runner 并影响答案。
- `mcp-stdio-tool-call`：MCP 工具发现及 Local Agent 工具循环。
- `local-agent-plugin-tool-call-debug-chat`：插件工具发现及 Local Agent 工具循环。
- `local-agent-tool-error-recovery-debug-chat`：插件工具执行错误作为工具结果返回模型，可产生最终恢复答案。
- `local-agent-tool-loop-limit-debug-chat`：重复插件工具请求在配置的最大工具迭代上限停止。
- `local-agent-combo-rag-compaction-tool-debug-chat`：一次调试聊天运行结合压缩历史、LangRAG 上下文及插件工具结果。
- `local-agent-multitool-rag-compaction-debug-chat`：一次调试聊天运行结合压缩历史、LangRAG 上下文及两个串行插件工具调用。
- `local-agent-parallel-tools-rag-compaction-debug-chat`：一次调试聊天运行结合压缩历史、LangRAG 上下文及同一轮中的两个并行插件工具调用。
- `local-agent-multimodal-debug-chat`：上传图片到达 `ctx.input.contents`。
- `local-agent-rag-multimodal-debug-chat`：同一用户消息携带图片时 RAG 检索仍正常。
- `local-agent-nonstreaming-debug-chat`：UI 流式禁用时，调试聊天仍返回完整可见响应。

## 通过标准

- UI 显示用户消息及机器人回复。
- 控制台无意外 React/运行时错误。
- 后端日志显示调试聊天请求已完成，而不是在插件/运行时调用中超时。
- 测试 RAG 或工具时，答案包含预期哨兵或工具结果，而非泛泛解释。
- `model_not_found` 或 `no available channel` 等服务商错误属于环境/模型可用性故障。除非同一模型在被测 Runner 路径之外可运行，否则不能证明 MCP、RAG 或 Local Agent Runner 故障。
- 可正常基础流式的模型仍可能在工具调用、多模态或非流式请求形态失败。含 `model_not_found`、`invalid api key` 或上游饱和的 `runner.llm_error` 及 `runner.tool_loop_error` 应视为环境/模型路由故障，直至用该准确形态的已知可用模型重新测试。

## 诊断 API

API 检查仅用于诊断：

- `GET /api/v1/pipelines/{uuid}` 确认已保存 Runner 配置。
- `GET /api/v1/tools` 确认可用 MCP/插件工具。
- `GET /api/v1/knowledge/bases` 确认可用知识库。
