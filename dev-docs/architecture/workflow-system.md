# 工作流处理器

带 `target_type: workflow` 的机器人路由将事件发送到 Workspace 所有的 graph。graph 为每种触发器保存一个 `start` 步骤；每个起点引出自己的流程。每个槽（步骤或分支步骤的一条分支）最多连接一个步骤，步骤可以有多个前驱，但拒绝环路。终止步骤无需出边。稳定节点 ID 是模板名称；显示名称可改变而不破坏引用。节点的 `position` 表示画布位置，不影响执行。

## 执行

`GET /api/v1/workflows/_/node-types` 的目录描述每种步骤的配置、输出和分支。执行器（`workflow/flow.py`）从实际触发的起点启动，沿一条路径执行，逐步记录渲染后的输入、输出、分支、耗时及错误。Jinja 表达式可以引用任意上游步骤的输出、`trigger`（实际触发的起点，供多流程共享步骤使用）、作用域记忆及时间。对某条路径跳过的步骤的引用会产生 `ref_maybe_empty` 警告，在该路径上渲染为空。仅实际触发的起点能到达的步骤上的错误阻止运行；所有起点均不可达的步骤是草稿，仅警告。工作流时区默认为 UTC。记忆作用域为 `run`、`user`、`group` 和 `workflow`。

消息路由对入口 Query 准入一次。交接到 Chat、Agent 或另一个工作流时复用该准入；替换文本必须通过入站内容过滤。目标回复使用各自正常的出站 hook 和策略。嵌套交接限制为八层。显式发送以所选对话为目标，而非回复原始消息。

## 触发器

起点的 `config` 是其触发器。保存时，`derive_triggers` 从可用起点写入 `workflow.triggers` 并附加各自 `start` ID；未完成的起点（`trigger_invalid`）及重复事件或命令的起点（`duplicate_start`）被报告且不触发。`start_for_event` 为事件选择最具体的起点。创建或更新请求中的 `triggers` 仅作为只有一个尚无触发器起点的 graph 的简写接受；随后 `upgrade_graph` 为每个触发器（及每个事件）生成一个指向原始首步骤的起点，对此前存储的 graph 也是如此，并将共享起点引用重写为 `trigger`。触发器：

- `message` 和 `event`：机器人路由将 `message.received` 或平台事件指向工作流。事件触发器列出具体事件或模式（`group.*`、`*`），绝不包含 `message.received`；`accepts_event` 匹配已投递事件，`accepts_route` 在保存机器人时检查路由（可能带通配符）是否与触发器重叠。`GET /api/v1/workflows` 返回每个工作流的 `event_patterns`，使路由选择器仅提供兼容工作流。带类型事件为 `start.event`（含 `start.event_type`）；没有聊天的好友及反馈事件回复给个人。
- `command`：`RuntimeBot._try_handle_workflow_command` 在系统及插件命令均未匹配后运行，因此重名时二者优先。复用机器人命令前缀，`admin_only` 使用机器人管理员列表，准入通过消息原本会匹配的路由的消息策略。参数按空格拆分，最后一个接受剩余内容（`parse_command_args`），并暴露为 `start.args`。`/help` 列出发送者可运行的工作流命令。
- `schedule`：`WorkflowScheduler` 每分钟唤醒，只考虑定时配置指定了本进程运行机器人的工作流。一个 Workspace 的机器人恰好在一个进程运行，因此无需额外锁，每分钟时隙仅触发一次。Cron（五个字段）或 `every` 分钟按工作流时区评估。每个目标获得自己的运行；`reply` 向该目标发送。停机时错过的时隙不重放。
- `webhook`：`POST /api/v1/workflows/hooks/<bot_uuid>/<workflow_uuid>/<secret>`（无认证，JSON 对象 ≤256 KiB）。机器人必须在本进程运行；保存时生成秘密，以常量时间比较。请求体为 `start.payload`。

定时任务和 Webhook 通过 `_run_event_delivery` 内的 `RuntimeBot.run_triggered_workflow` 运行，后者打开 Cloud 所需的租户作用域。

## 平台与事件动作

`platform` 步骤共享 Agent 平台工具目录（`agent/runner/platform_tools.py`，由 node-types 端点作为 `platform_tools` 返回），通过 `execute_platform_tool` 执行。每次运行携带类似 Agent 运行形态的会话：机器人路由使用 `RuntimeBot._workflow_platform_context` 冻结事件目标；定时及 Webhook 仅携带自身目标，所以事件作用域工具（`event_*`）在其中失败。事件工具绑定触发消息、成员、群组或请求（`event_respond_friend_request` 使用真实 `request_id`）；平台工具接受显式 ID，可在另一机器人运行。消息仅通过 `reply`/`send` 发出，因此拒绝 `event_reply`、`platform_send_message` 及 `request_interaction`。目录之外的标准 API（`edit_message`、`forward_message`、按 ID 处理请求、`upload_file`、`get_file_url`）及适配器 `call_platform_api` 动作在检查 `get_supported_apis()` 后直接调用适配器。

## 统一 API

步骤仅通过 Unified API（`pkg/api/application`）访问 LangBot。`workflow_operations.bind` 为运行提供 `runtime.api`，后者使用 `WorkflowExecutionContext` 调用 `ExecutionAPI`；每次调用检查部署位置并进入租户作用域。`workflow_operations.py` 列出工作流可调用操作：与插件共享 ID 的操作使用相同实现（`capabilities.py`，亦支持插件动作），作用域 `workflow` 标记仅工作流具有的操作（`invoke_tts`、`invoke_asr`、`run_code`、`http_request`、`state_update`、`conversation_messages`、`run_agent`、`run_processor`）。它们不属于插件目录或 SDK 快照。

`operation` 步骤以限定为已保存 graph 中操作的 `workflow` 处理器主体调用暴露级别为 `all` 的任意 Workspace 操作。新增操作需要其权限（`WorkflowService.check_grants`），草稿试运行及步骤内 Agent 亦如此。试运行中变更为模拟执行。

工作流管理本身为 Workspace 目录中的 `workflow.*`（定义、运行、版本及数据表）；HTTP、`/operations`、插件和 Agent 共享处理器，MCP 通过 `api/mcp/declarative.py` 暴露全部处理器（数据表工具名为 `*_workflow_data_table*`，使 MCP 用量归类为 `mcp:workflow`）。`lbctl` 将其映射为 `workflow …` 命令。

新增步骤能力归此目录所有，而非归步骤所有。

## Agent、处理器及工具

`workflow/agents.py` 通过 Agent 运行编排器运行 Agent。`agent` 步骤包含 Agent 配置（`runner`、`runner_config`、`allowed_tools`、`allowed_platform_tools`），没有自己的 Agent，故绑定不携带 `processor_id`。`deliver: reply` 仅在真实机器人收到消息时启用编排器回复（流式、文件）；否则收集答案，并针对 `reply` 通过工作流回复路径发送。收集过程中不提供 `event_reply` 和 `request_interaction`，使仅流程决定输出。`fields` 要求 JSON 对象，由 `workflow/structured.py` 读取。

`call` 以相同方式使用现有 Agent，并通过 `runtime.call` 访问 Chat、工作流及插件处理器。Chat 作为自己的已准入 Query 运行；`workflow/delivery.py` 记录其答案，收集期间扣留。`tool` 按名称、来源及来源 ID 在 Host 目录解析一个工具，将参数转换为其 schema 所需类型，通过工具管理器执行。插件或 MCP 服务器可提供的能力不单独增加步骤。

除起点及条件外，任意步骤可设置 `on_error: continue` 并获得 `error` 输出；`flow.RETRYABLE` 步骤可设置 `retry`。同一人在同一聊天的运行按工作流串行化（`WorkflowService.execute_workflow`），嵌套和试运行除外。

## 事件动作

`platform` 步骤通过 `execute_platform_tool` 执行事件动作，像 Agent 运行一样绑定到事件。`check_event_action` 拒绝事件不提供或没有目标的动作；当流程所有起点均不提供该动作时验证报告 `event_action_mismatch`。回复消息之外的其他事件为 `event_reply`，因此适配器的 `reply_to_event` 生效。`ask` 为 `request_interaction`：使用处理器类型为 `workflow` 的 `InteractionManager`。试运行中动作返回与真实结果形态相同的模拟结果。

`ask` 等待期间，`runtime.pause` 归还每用户队列，`runtime.idle` 结束处理中指示器并调用 `platform/event_waiting.release`，使逐个投递事件的适配器继续。等待不计入运行时间。

## 设置与秘密

`graph.settings` 保存带类型值，以 `settings.<key>` 读取。类型 `secret` 的值在每次 API 响应中掩码（`public_graph`）；保存掩码 graph 时保留（`keep_secrets`）；复制及导出时丢弃；运行记录及错误中替换（`hide`）。

## 旁听

`bots.plugin_processors` 中带 `kind: workflow` 的条目与主路由一同运行工作流。监听器跳过消息准入，不显示输入状态指示器，不写入消息记录。

## 循环、延迟及数据表

`loop` 拥有固定分支 `each` 和 `else`。`flow.execute_flow` 保持开启循环的栈：某项路径结束（无下一步骤）时，遍历器从 `each` 开始下一项；最后一项结束后从 `else` 继续，`results` 保存每次遍历最后一步的输出。嵌套循环通过栈运行；即使在循环内，`handoff` 也结束运行。每次运行最多执行 `flow.MAX_STEPS`（1000）步，每次遍历均计数。`steps.loop_items` 将列表、多行文本、JSON 列表、对象及次数转换为项（最多 500 项）。

`delay` 像 `ask`（`flow.WAITING`）一样暂停运行预算，并像 `ask` 一样在休眠期间进入 `runtime.idle`/`runtime.pause`，使机器人及对话可以接收其他消息。最长持续 24 小时，保留于内存：进程停止会丢弃等待中的运行。试运行（`runtime.simulate`）无需等待便返回。

数据表是 `workflow_tables` / `workflow_table_rows`（迁移 0065，RLS）中的 Workspace 行。`api/http/service/workflow_tables.py` 验证带类型列（文本、数字、布尔、日期），在 Python 中对每表最多 10,000 行过滤；每 Workspace 最多 100 张表，每表最多 50 列。`table` 步骤仅通过作用域为 `workflow` 的 Execution API 操作 `data_table` 访问；模拟运行真实读取并检查写操作，但绝不执行写操作。

## 版本历史

`WorkflowService.update_workflow` 在每次变更定义字段（`name`、`graph`、`timezone`）前后将定义保存在 `workflow_versions` 中；定义不变不增加版本，超过 50 个的最旧版本被删除。`restore_version` 通过正常更新路径写回旧版本（重新检查授权），所以恢复本身是带注释 `restore:<n>` 的新版本。版本读取像工作流本身一样掩码秘密。

## 记录与可观测性

- **运行记录。** 每次运行写入 `workflow_executions`（状态 `running` → `completed`/`failed`、触发器、机器人、会话、错误）及其步骤；时间像其他监控数据一样为无时区 UTC。试运行触发器为 `test`，是监控的调试行。自启动起 25 小时后（超过任何等待时长）仍为 `running` 的运行，由每小时 `workflow_runs` 维护标记为失败，因为其进程已停止。
- **监控。** `MonitoringService.get_executions` 将运行列为来源 `workflow`（`target_kind: workflow`、`trigger`、`status_reason`），纳入 `summary.by_source.workflow`、状态分组及耗时百分位统计，并按处理器过滤器（`pipeline_ids`）过滤。工作流路由还将收到的消息及每次回复写入 `monitoring_messages`（`handled_by: workflow:<uuid>`，运行失败时为 `status: error`），供会话和 `history` 步骤使用；这些行排除在 Chat 执行列表外，使运行仅列出一次。WebUI 在工作流的运行历史中打开工作流行（`/home/workflows?id=…&tab=logs&run=…`）。
- **处理中。** `WorkflowService` 在运行开始及结束时通知 `inflight_hub`；运行中行（包括等待 `ask` 或 `delay` 的运行及定时或 Webhook 运行）显示在处理中栏。
- **模型调用。** `invoke_llm` 操作通过 `monitoring_service.record_llm_call`（处理器 = 工作流）记录 `llm` 步骤的每次模型调用，使用 `request_policy.llm_call_observer`；Agent 步骤如常由 Agent 编排器记录。不记录试运行。
- **日志。** 每个结束运行记录一行 `workflow_run run_id=… workflow=… trigger=… outcome=… steps=… duration_ms=…`（失败时带错误的 warning）；机器人路由另外写入路由追踪。
- **遥测。** 心跳携带每 Workspace 的 `workflow_count` 和 `workflow_table_count`。用量计数器（`telemetry/usage.py`）为 `workflow.run{trigger, outcome}` 和 `workflow.step{step, outcome}`（排除试运行）；`kb.retrieve` 来源为 `workflow`，MCP 用量分组包含 `mcp:workflow` 和 `mcp:schedule`。每次运行在执行链中获得模式为 `workflow` 的 `runner` 节点；无平台事件的运行（定时、Webhook、试运行）打开自身执行链，试运行标为 `debug`。LangBot Space 必须接受这些字段：见 langbot-space 的 `docs/usage-telemetry.md`。

`history` 步骤以文本读取消息记录。运行记录及已过期记忆遵循监控保留期限。

## 值

`workflow/values.py` 保存自然语言规则。仅含一个引用的模板在条件、`set`、`remember`、`transform` 和代码输入中保留原生类型（`flow.NATIVE`）；其他场合渲染为文本。布尔值以 Workspace 消息语言读为是/否，程序读取的步骤除外（`flow.MACHINE`）。条件按语义比较：`is_true`/`is_false` 接受布尔值及其词语，数字按数值比较，列表按项比较。

`set`（Constant，常量）向 `memory.run` 写入带类型值，因此设置同名的分支共享一个变量；仅当某路径没有设置其中任何一个时，`ref_maybe_empty` 警告。`transform`（Convert，转换）对一个值应用一项操作。编辑器在 `web/src/app/home/workflows/lib/types.ts` 推导类型、固定选项及提供的比较方式。

## 媒体

`tts` 将合成音频存储到媒体缓存，返回 `/api/v1/files/media/<file>` 引用。`asr` 读取该引用。`reply`/`send` 将缓存媒体作为 base64 嵌入，因为适配器不能获取相对 LangBot URL；其他图片或语音 URL 必须通过出站 SSRF 检查。

## 使用 Workspace 助手搭建

助手读取 `workflow_guide`，使用 `check_workflow` 起草，使用 `save_workflow` 写入（始终确认）。`workflow/guide.py` 是其读取的文本：新增步骤类型需要在 `guide.STEPS` 添加条目，新增触发器种类在概述中添加。`api/http/service/workflow_builder.py` 将部分草稿合并进已存储 graph（未提到的步骤保留，`remove` 删除步骤），检查 graph，使用 `flow` 的 `sample` hook 模拟每个起点，生成供确认的预览。新工作流以禁用状态保存。

`api/graph_secrets.py` 在模型看到 graph 前掩码秘密，在 graph 返回时恢复；无法恢复的掩码是错误，不作为值保存。通用脱敏（`api/secrets.py`）对形如 graph 的任意值使用此机制。

编辑器与助手通过 `web/src/app/home/components/assistant-bridge.ts` 通信：`askAssistant` 预填请求，工作流保存时发出通知，使已打开的编辑器重新加载，除非有未保存编辑。运行在 40 个模型轮次后暂停；每实例最多同时 16 个运行，每 Workspace 4 个。

### 助手所在位置

`app-shell/AppShell.tsx` 将应用构建为位于外层上的一个界面（`data-slot="app-surface"`）。外层包含底部栏（`data-slot="app-bar"`：开始处为进行中的工作，末尾为助手按钮）及助手；从 1024 px 起助手位于界面侧面，低于此宽度则覆盖在其上。界面缩小，使页面不被遮挡；固定于页面的内容必须在界面内使用 `absolute`，而非相对于窗口 `fixed`。当助手使剩余空间少于 1100 px 时，折叠侧边栏直至空间重新充足，不修改已保存偏好。

画布页面占满整个界面（`layout.tsx`）：控件通过 `PageHeaderContext` 渲染进顶部栏，使上方只有一个栏。起点及工具浮在画布上，窗格使画布过矮时隐藏。

### 助手运行

运行归启动它的进程所有，而非请求。持久化作用域归一个任务所有，因此任何子任务（心跳、受保护保存）均打开自身作用域。运行每 15 秒更新 `updated_at`；没有本地运行且 60 秒未更新的 `running` 对话被判为 `interrupted`。停止会取消任务，若 10 秒内未结束，则以新修订结算对话，使该运行不能再保存。

`POST .../steer` 将消息入队，在下次模型调用前添加；它替换待处理确认或选择。`_finish` 在仍有等待消息时拒绝结束轮次，之后 `steer` 返回 `stale_turn`，客户端据此发送普通消息。

`open_page` 接受页面名称和 ID，绝不接受路径；`assistant_pages.resolve` 检查页面是否存在于 Workspace 中。标签页可见且其面板显示对话时，每两秒向 `POST .../view` 报告。选择一个标签页（有焦点的；否则请求者；否则最近的），在下次报告时收到请求并答复是否打开；超时的请求绝不在之后执行。`useUnsavedChanges` 报告编辑时客户端拒绝；新编辑器应调用它。

### 页面上下文及实时草稿

消息及引导可以携带 `page`：页面名称、ID、选中步骤及是否有未保存编辑。`assistant_pages.describe` 在调用者 Workspace 中解析并随用户消息保存一行（`page`，不属于消息文本）；`model_context` 仅将该行置于对应消息之前，因此较早消息保留原发送页面，提示词前缀不变。

`assistant_draft.LiveDraft` 在 `check_workflow` 和 `save_workflow` 参数流式输出时扫描一次。每个完成步骤单独解析并版本化；`changes(since)` 仅返回读者未知内容及正在编写步骤的普通值。流每秒最多发送五个更新，未读更新合并（`Frames`）；轮询读者获得完整草稿。读取从不阻塞模型，损坏的 JSON 在调用完成前不显示内容。

`start_workflow` 无需确认即可创建空且禁用的工作流（此前在对话中留空的工作流会复用），启动实时草稿并打开它，所以新工作流像变更一样受到观察。

`check_workflow` 为各草稿命名（`d1` 等）。向后续检查或保存传递 `draft` 表示“那个草稿，加上这些差异”；`expand_draft` 在审查前将完整草稿写入调用，因此确认内容是完整的。

助手正在工作于打开的工作流时（`useDraftWorking`），`AssistantOverlay` 覆盖编辑器并接收每次点击，编辑器和顶部栏动作均为 `inert`，窗格保持关闭。停止时先关闭此处的草稿，即使停止未成功传达，画布仍可使用。`FlowCanvas` 在草稿待确认、保存后（`fitKey`）及预览结束时显示整个工作流。

在浏览器中，`workflow-draft.ts` 在 React 状态之外保存草稿，所以仅该工作流的编辑器渲染。`lib/draft.ts` 将其覆盖在已保存 graph 上；编辑器在画布周围将上下文替换为只读，编辑、撤销和保存仍在底层继续。保存后草稿保留到已保存 graph 完成渲染。

### 网页、仓库及插件包

`web.search`、`web.fetch` 和 `web.repository.files`（`application/web_operations.py`）是暴露级别 `all` 的 Workspace 操作；无 HTTP 路由和 MCP 工具，因为 MCP 客户端拥有自己的网页访问能力。`utils/web_page.py` 是唯一读取器：检查实际连接地址而非仅名称，手动跟随最多五次重定向，并读取最多 2 MB 文本。

`web.search` 调用 Workspace 的 LangBot Models 服务商的 `langbot-web-search` 模型，所以账号、积分、退款及日志均遵循模型调用机制。搜索作为产品功能提供；绝不新增向 LangBot 外部调用者返回厂商结果的端点。

读过私有数据的模型不得通过地址将数据发送出去。因此 `assistant_web.py` 仅允许用户写出的地址、搜索结果、本对话已读页面链接及用户指定 GitHub 仓库的文件；`assistant.py` 对工具及 `workspace_call` 同样应用规则。

`plugin.install.artifact` 安装调用者作为 Artifact 所有的包（暴露级别 `assistant`，始终确认）；`plugin.install.artifact.preview` 读取它。原始字节从不经过模型。

### 助手沙箱

`box/assistant.py`（`ap.box_service.assistant`）为助手提供每 Workspace 一个沙箱。无独立执行 API：每次调用开启 Core 托管运行身份，通过 `RunnerBoxService.bind(..., durable='assistant')` 绑定，使用 Runner 原生工具及文件交换。`state()` 是决定能否使用的唯一位置；其代码由 `AssistantSandbox.tsx` 解释，`sandbox_note` 告知模型。仅在状态为 `ready` 时提供工具。`assistant.sandbox.get/update/reset` 管理沙箱（暴露级别 `none`）。

Box 持久工作区（`BoxSpec.durable_workspace`）保留文件：Runtime 按 Workspace 和名称而非会话分配目录，会话消失后保留目录，仅通过 `box_delete_durable_workspace` 删除。E2B 暂停沙箱而非终止，并根据元数据再次找到沙箱。`RunnerBoxService.sessions()` 和 `bind()` 排除具有持久工作区的会话，因此插件、Agent 与工作流不能访问它。Runtime 在文件属于另一用户的容器内部测量并清空目录。

## 编辑及测试

通过 `/api/v1/workflows` 创建或更新 graph。详情及更新响应包括 `workflow` 和 `issues`；无效定义可以编辑但无法执行。`POST /<uuid>/test` 接受 `text`、`session_type` 以及可选未保存的 `graph` 和 `triggers`、模拟平台事件的 `event`（`{type, data}`）、`start` ID，对于 Webhook 起点还接受 `payload`。试运行使用类似 Agent 调试的 WebUI 调试会话，因此各平台及事件动作均模拟执行，绝不到达机器人。以 `/` 开头且指定工作流某个命令的文本解析为 `start.args`。已保存的测试要求 `runtime.operate`；草稿额外要求 `resource.manage`。测试捕获回复，而非回复平台用户。响应含执行 UUID、状态、错误、交接、回复及有序步骤。使用 `GET /<uuid>/executions` 和 `GET /<uuid>/executions/<execution_uuid>` 检查已记录运行。

## 隔离定时消息输入

带 input_text 的工作流定时任务在隔离定时会话中，从消息起点运行已保存 graph。无机器人、目标、自定义起点或回复发送者。可选 expected_updated_at 固定 workflow.list 报告的修订。运行记录为定时执行。引擎使用与其他真实工作流相同的已验证 graph 快照及操作授权。有界 JSON result_summary 包含 workflow_uuid、execution_uuid、最多 4,000 个回复字符、截断标志及前 32 个节点标签、类型与状态。不复制步骤负载。结果不明确的动作之后发生失败时，绝不自动重放。无 input_text 的定时任务保留原结果格式。这扩展现有定时动作负载，不新增 Workspace 操作或改变 SDK 协议。
