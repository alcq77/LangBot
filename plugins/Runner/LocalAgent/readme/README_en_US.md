# Local Runner

LangBot 官方 Runner 插件，适用于本地、LangBot 托管的 Agent 路径。

此 Runner 是 LangBot Runner Protocol v1 的使用方。LangBot 提供
Host 基础设施、授权、事实及拉取 API；Runner 负责面向模型的 Agent 行为，
例如提示词组装、历史选择、工具循环、RAG 编排及可选上下文压缩。

## 兼容性

此构建要求 `langbot-plugin>=0.7.37,<0.8`。使用同一 checkout 的 Core、Plugin Runtime 和 SDK。Runtime 在加载 Runner 前拒绝不兼容的软件包。CI 使用 `uv sync --locked --extra dev` 安装仓库内的 SDK 并检查其 API 契约。

LocalAgent 从 `ctx.get_scheduled_task()` 读取已验证的任务分配，通过 `await ctx.get_prompt()` 获取本轮引用资料。工具调用复用该上下文。

## 范围

此仓库不定义 LangBot Host 协议，而是使用 LangBot 生成的 Protocol v1 运行上下文。
权威协议来源为 `LangBot/docs/agent-runner-pluginization/PROTOCOL_V1.md`；
此 README 只记录 Local Agent 如何使用该契约：

- `ctx.event`：当前触发器的事件优先元数据。
- `ctx.conversation`、`ctx.actor`、`ctx.subject`：当前运行作用域元数据。
- `ctx.input`：当前结构化输入，包括文本、多模态内容和轻量附件/文件引用。
- `ctx.context`：上下文句柄、内联策略和可用拉取 API。Local Agent
  使用 Host 历史 API 获取对话历史，而非适配器引导数据。
- `ctx.resources`：运行作用域中获授权的模型、工具、知识库、技能及存储能力。
- `ctx.state`：由 Host 投影的小型当前运行状态。
- `ctx.runtime`：运行时元数据，例如截止时间、追踪 ID、迁移适配器路径的查询 ID 以及 Host 元数据。
- `ctx.delivery`：Host 投递界面及流式/编辑能力。
- `ctx.config`：Runner 绑定配置。
- `ctx.adapter`：迁移适配器字段；不属于 Protocol v1 核心，也不是放置提示词、历史、RAG 结果、工具 schema 或获授权资源的位置。

LangBot 默认不内联完整对话历史。Runner 需要更多上下文时，应通过
`RunnerAPIProxy` 使用获授权的 Host API，例如模型、提示词、历史、工具、知识库、状态及存储 API。

Runner 组件应通过 `self.get_run_api(ctx)` 获取该代理。
不应使用普通非 Runner 插件组件使用的旧版 `self.plugin` 代理。
SDK 代理的导入路径为
`from langbot_plugin.api.proxies.runner import RunnerAPIProxy`。

## Runner ID

`plugin:langbot-team/LocalAgent/default`

## 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| model | model-fallback-selector | 是 | primary: '', fallbacks: [], reasoning: {} | 带备用模型的 LLM 模型 |
| timeout | integer | 否 | 300 | Runner 总执行超时（秒）。设为 `0` 或 `null` 仅禁用插件本地超时；Host 截止时间仍生效。 |
| prompt | prompt-editor | 是 | system: "You are a helpful assistant." | LangBot UI 中编辑的默认 system 提示词 |
| remove-think | boolean | 否 | false | 在受支持的情况下，请求 Host 模型 API 移除服务商思考输出 |
| knowledge-bases | knowledge-base-multi-selector | 否 | [] | RAG 知识库 |
| advanced-settings | boolean | 否 | false | 显示高级检索、工具、超时及上下文控件；仅影响表单可见性 |
| date-grounding | boolean | 否 | `true` | 添加当前 UTC 日期和验证指导 |
| knowledge-tool-enabled | boolean | 否 | false | 允许模型使用 `knowledge` 对选定且获授权的知识库额外搜索。自动检索仍启用。使用兼容 Core 和 SDK 时，模型可读取全文命中周围的段落或逐页浏览文档。 |
| retrieval-top-k | integer | 否 | 5 | 每个知识库请求的检索结果数 |
| rerank-model | rerank-model-selector | 否 | '' | 用于改善检索的重排序模型 |
| rerank-top-k | integer | 否 | 5 | 重排序后保留的 Top-K 结果 |
| max-tool-iterations | integer | 否 | 100 | 工具调用后续迭代的最大次数 |
| tool-execution-mode | select | 否 | parallel | 同批工具执行：`parallel` 或 `serial` |
| max-tool-result-chars | integer | 否 | 20000 | 注入下一模型请求的序列化工具结果最大字符数 |
| context-history-fetch-limit | integer | 否 | 50 | 从 Host 历史 API 拉取的会话记录消息数 |
| context-window-tokens | integer | 否 | 200000 | 备用上下文窗口；若有 Host 模型元数据，则作为上限 |
| context-reserve-tokens | integer | 否 | 16384 | 为模型响应和服务商开销保留的 token，最多限制为有效窗口的 25% |
| context-keep-recent-tokens | integer | 否 | 20000 | 压缩触发时保留的近期历史 token 数 |
| context-summary-tokens | integer | 否 | 8000 | 为已压缩的较早历史插入的确定性摘要最大 token 数 |

`prompt` 是静态绑定默认值。当 LangBot 暴露
`ctx.context.available_apis.prompt_get` 时，Local Agent 通过
`RunnerAPIProxy.get_prompt()` 拉取预处理后的有效提示词，并代替静态默认值使用，
以保留 `PromptPreProcessing` 的变更。如果提示词 API 不可用，Local Agent 回退至
`ctx.config.prompt`。

`remove-think` 是 Local Agent 首个受支持的思考输出控制项。
启用后，Runner 对流式和非流式调用均向 Host 模型 API 传入 `remove_think=True`。
它不是 Pi 风格的思考等级控制；仅在当前 Host 模型适配器支持该标志时请求移除服务商思考输出。

技能支持由 Host 中介。Local Agent 声明 `skill_authoring` 时，
LangBot 在 `ctx.resources.skills` 中列出当前流水线可见的技能事实，
并根据同一可见性策略暴露 Host 所有的 `activate` 和 `register_skill` 工具。
调用 `activate` 返回完整 `SKILL.md` 指令作为工具结果，
并注册技能包，以便在 `/workspace/.skills/<skill-name>` 下解析 Box 挂载。
Local Agent 通过 Host API 使用技能事实及工具，并决定如何向模型呈现工具 schema、工具结果、提示词上下文或 MCP 界面。

旧版单数 `knowledge-base` 值必须在 Runner 执行前由 LangBot 配置迁移规范化。
Local Agent 仅读取清单定义的 `knowledge-bases` 绑定配置。

`max-tool-result-chars` 是面向模型工具消息的 Runner 级安全回退限制。
字符串、序列化 JSON 与错误结果均在作为 `role="tool"` 消息追加至下一模型请求之前加以限制。
超大的非错误工具结果以有界预览报告；Local Agent 不持久化 Runner 所有的大结果资产，
也不为其暴露内部读取工具。
大文件和生成资产应由沙箱或 Host 工具以沙箱路径、URL 或其他显式外部引用返回，不应内联文件内容。

`tool-execution-mode` 控制同一模型轮次发出的工具调用。
`parallel` 并发执行同批调用，但仍按原顺序写回工具结果消息。
`serial` 逐个执行。

当工具动作已完成用户可见工作且应跳过自动后续模型调用时，
工具可以返回顶层 `terminate: true` 运行时提示。仅当该批次所有最终工具结果均设置
`terminate: true` 时，Local Agent 才提前停止；混合批次正常继续。
该提示从面向模型的 `role="tool"` 消息中剥离，因此不会成为下一服务商请求的业务数据。

沙箱或 Host 工具已返回显式 `path` 字段时，Local Agent 将其视为权威沙箱引用。
如果周围结果很大，模型与 Host 事件仅接收这些引用和有界预览。

## 上下文管理

本地 Agent 应视为 Runner 所有或混合上下文型 Runner：

- LangBot 内联当前事件/输入及上下文句柄。
- Runner 通过获授权的 Host 历史 API 拉取会话记录历史。
- Runner 决定是否分页读取历史、摘要、压缩，或从头构建模型请求。
- 大文件、图片、音频及工具输出应通过沙箱路径、URL 或其他显式引用使用，而不是大体积内联负载。

Local Agent 当前使用 Runner 所有的上下文流水线：

1. 组装有效提示词、Host 会话记录历史、RAG 上下文和当前结构化输入。
2. 若 `ctx.runtime.metadata` 提供 Host 模型上下文窗口，则使用该窗口，但受 Runner 绑定
   的 `context-window-tokens` 限制。若 Host 元数据不可用，`context-window-tokens`
   为备用窗口，默认 20 万 token。
3. 通过 Host 的 `count_tokens` API 统计最终服务商形态消息。LangBot 使用当前模型请求器实现；
   LiteLLM 请求器使用 `litellm.token_counter`，消息与工具 schema 与真实模型请求相同。
   Host 未暴露 token 计数时，运行时上下文预算安全失败。
4. 当组装后的上下文超过有效输入预算
   （`window - reserve`，小窗口时限制 reserve），使用获授权 Host 模型 API 生成结构化检查点摘要，
   封装到含 `<conversation_summary>...</conversation_summary>` 的 `system` 消息中，
   并保留受 `context-keep-recent-tokens` 限制的近期历史尾部。
   若 Host 暴露状态 API，Local Agent 将摘要作为对话作用域的压缩检查点持久化到
   `runner.compaction.checkpoint`，以 `covers_until` 为锚点；
   后续运行复用它，然后拉取该游标后面的会话记录条目。
   模型摘要失败或返回空内容时，Local Agent 回退到确定性有界摘要。
5. 每个模型轮次前重新运行上下文转换，包括工具调用后续轮次，
   以便在下一服务商请求之前对工具结果和助手工具调用进行预算计算。
6. 若服务商在生成任何流式内容前以类似上下文溢出的错误失败，
   以更激进的重试预算压缩当前循环上下文，重试模型轮次一次，再暴露 `run.failed`。
7. 若一次运行的首个回答既无文本也无工具调用，将其视为空响应：
   切换至下一配置的备用模型；没有剩余备用模型时，以 `runner.empty_response`
   使运行失败，由流水线错误处理回复用户。工具运行后的正常空停止仍完成运行。

这不是 `max-round` 行为。历史不按轮数选择；Runner 对提示词、当前输入、摘要及近期历史统一计算预算，
遵循 Pi 风格的上下文阈值与逐轮转换形式。
当 Host 未暴露状态 API 或无法解析检查点时，Local Agent 回退至此前的尾部历史行为。
token 计数仍由 Host `count_tokens` 提供；没有运行时启发式 token 计数回退。

流水线适配器数据刻意保持窄范围。Local Agent 不使用 `ctx.adapter.extra.prompt`；
可用时提示词交接通过运行作用域的 Host 提示词 API 进行。
新 Runner 逻辑应优先使用事件优先上下文与 Host API，而非适配器字段。

## 使用的 Host API

模型、提示词、历史、状态、存储、工具、知识库、重排序及引导访问均通过 `RunnerAPIProxy`。
LangBot 使用当前 `run_id`、运行作用域资源策略/可用 API 及调用者插件身份验证这些调用。

Local Agent 不得将 Runner 进程的文件系统作为 Agent 能力暴露。
沙箱化部署中，文件访问由注册在 `ctx.resources.tools` 中的 Host/沙箱工具中介；
模型可请求这些工具，Runner 通过 `RunnerAPIProxy.call_tool()` 调用。
此处“Local”表示 Agent 循环作为 LangBot 插件在本地运行，
而非模型可以读写 Runner 机器上的任意文件。

技能激活使用同一工具路径。如果 Host 在运行允许的工具中暴露 `activate`，
模型像调用其他函数工具一样调用 `activate`，Local Agent 通过
`RunnerAPIProxy.call_tool()` 转发；技能激活不要求单独 Runner 动作。

典型本地 Agent 用法：

- 调用获授权的 LangBot 托管模型。
- 调用获授权工具。
- 检索获授权知识库并重排序结果。
- 为模型请求分页获取会话记录历史。
- 在轮次边界拉取获授权的引导输入。

Runner 不得绕过 `ctx.resources` 或调用 Host 私有管理器，
访问未授权的模型、工具、知识库、存储或平台 API。

## 能力

- `streaming`：支持
- `tool_calling`：支持
- `knowledge_retrieval`：支持
- `multimodal_input`：支持
- `skill_authoring`：支持
- `interrupt`：支持
- `steering`：支持

`interrupt` 为协作式中断。Host 暴露运行台账 API 时，Local Agent
在运行边界和流式事件边界通过 `RunnerAPIProxy.run_get()` 轮询当前运行。
如果 Host 已记录 `cancel_requested_at`，Runner 停止并发出 `run.failed`，
带 `code="cancelled"`。

`skill_authoring` 表示技能可用时，Local Agent 可接收 LangBot 的 Host 所有
`ctx.resources.skills` 事实及 `activate`/`register_skill` 工具。
技能仍归 LangBot/Box 所有；Runner 负责从这些 Host 能力组装面向模型的提示词、工具 schema、工具结果或 MCP 适配器的方式。

Local Agent 支持重入，不在插件实例中保留可变的每对话状态。
每次运行都可拉取 Host 历史。Host 状态 API 可用时，通过
`RunnerAPIProxy` 持久化压缩摘要检查点，后续运行可从
`runner.compaction.checkpoint` 恢复。不会在 Host 托管状态/存储之外持久化外部会话 ID 或 Runner 所有记忆。

## 事件系统边界

此插件不实现 LangBot EventGateway、事件订阅、事件通知、调度器或事件扇出。
这些系统归 LangBot Host 或独立的事件分支所有。
此 Runner 仅使用 LangBot 通过 Runner Protocol v1 投递的运行上下文。

## 当前边界

此插件是 LangBot 本地 Agent Runner 的目标外部实现。
LangBot 内部 Runner 代码可作为参考资料，但其 Host 私有结构不得成为插件 API。

## 贡献

欢迎贡献。可改进的领域包括：

- Protocol v1 适配器修复
- 历史/状态/存储 API 使用
- 工具循环与 RAG 行为
- 多模态输入处理
- 针对性测试及文档改进

## 原生 Runner 迁移决策

Runner 描述符中的所有设置均属于**每条流水线的 Runner 绑定**
（`ai.runner_config[plugin:langbot-team/LocalAgent/default]` / 已解析的 `binding.runner_config`），而非插件全局设置。
`model.reasoning` 是从模型 UUID 到服务商中性等级的映射，默认 `{}`：
`provider_default`、`disabled`、`enabled`、`minimal`、`low`、`medium`、`high`、`xhigh`、`max`。
Host 必须将描述符声明的模型选择器中的这些覆盖冻结进运行授权快照，
并在每次主模型、备用模型、工具后续及摘要请求中，将其应用至获授权且请求局部的模型副本。
插件不转换厂商参数，也不添加 SDK/传输提示。
这要求 Host 具备上述绑定至模型的桥接能力；仅保存映射不能证明服务商推理已变化。
`remove-think` 控制输出过滤，而非推理力度。

`date-grounding` 默认为 `true`：在计算 token 预算前，Runner 将当前 UTC 日期及时间敏感事实验证提醒追加至第一个 system 提示词，
或创建一个 system 提示词。UTC 是显式的，而非推断的用户时区。
由另行管理的提示词提供时间依据时设置 `false`。
有效 Host 提示词优先于静态提示词。保留 SDK 合法的结构化消息内容及元数据；
畸形内容验证失败，而非静默消失。

迁移时保留新的默认值：token 预算与检查点压缩替代
`max-round`（不存在轮数到 token 的转换）；工具结果仍限制为 20,000 字符；
运行超时仍为 300 秒；工具迭代仍为 100；检索仍受限并与用户消息分开。
`timeout=0`/`null` 仅禁用插件本地截止时间，永不禁用 Host 截止时间。
`retrieval-top-k=5` 为每个知识库请求五个条目，在没有重排序时合并保留五个块；
`rerank-top-k=5` 限制重排输出。这些刻意不同于原生的无限制检索默认值。

`tool-execution-mode=parallel` 保留为独立工具的新默认值，结果按源顺序返回。
**完成顺序不等于执行顺序：** 有副作用或具依赖关系的调用可能发生竞争。
对于有序写入/动作，选择 `serial`；两种模式都不会扩大 Host 白名单。
工具、MCP 附件/可见性、技能及 Box 会话隔离仍由 Host 授权管理；不要将其复制到插件全局配置。
旧版 `knowledge-base` 及字符串 `model` 需要显式迁移为 `knowledge-bases` 和模型选择器。
Box 作用域/历史导入需要 Host 特定迁移决策；token 压缩不导入旧会话记录或共享文件。

## Box

`box-enabled`：启用沙箱执行及文件工具。`box-session-id-template`：默认为 `{launcher_type}_{launcher_id}`，实现每聊天复用；`{global}` 在 Workspace 内共享。模板还支持 `{sender_id}`、`{bot_id}`、`{run_id}` 及公开请求变量。Runner 选择 Box、导入输入，并在成功完成时显式导出本次运行的 outbox。
