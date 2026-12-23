---
name: langbot-mcp-ops
description: 通过内置 MCP（模型上下文协议）服务操作 LangBot 实例。AI 智能体需要通过 MCP 而非原始 HTTP 管理 LangBot（列出、创建、更新、删除机器人、智能体、聊天、模型、知识库、MCP 服务及技能）时使用。涵盖 /mcp 端点、API key 认证（Web UI 的 lbk_ key 及 config.yaml 全局 key）、工具接口及客户端配置。触发词为 "langbot mcp"、"manage langbot via mcp"、"langbot /mcp"、"langbot mcp server"。
---

# LangBot MCP 操作

LangBot 公开 **MCP 服务**，使 AI 智能体能够以程序方式管理实例。它反映 Application API 目录（`pkg/api/application/`；参见根目录 `AGENTS.md` 中统一 API）的显式允许列表。每个工具复用目录中 `Operation` 的输入结构、权限、租户范围及审计行为。MCP 专用适配器限于 Artifact 字节转换。

## 端点

### 命名、消息策略及插件启用

WebUI 将流水线处理器称为 **Chat**（中文：聊天）。工具名称、HTTP 路径、字段（`pipeline_uuid`、`target_type: "pipeline"`）及 `pipeline` 处理器类型保留旧标识符。

`bot_data.message_policy` 保存机器人级消息策略：`trigger`（群组响应规则、访问控制、忽略规则、消息聚合）、`safety`（内容过滤、速率限制）、`output`（长文本、强制延迟、`at-sender`、`quote-origin`、异常处理及提示文字）和 `plugins`。它应用于每条路由上的 `message.received`：聊天、智能体和插件命令。各 `event_bindings[]` 项可携带相同结构的 `policy` 覆盖。在 `update_bot` 中省略 `policy` 保留已有覆盖；发送 `"policy": null` 移除它。HTTP `GET /api/v1/platform/bots/_/message-policy/metadata`（无 MCP 工具）返回表单结构和 `default`（新机器人）、`neutral`（准入全部、不改变任何内容）值。聊天配置不再保存 `trigger`/`safety` 或通用 `output` 项；仍接受发送这些项的旧客户端，但忽略这些键。

`message_policy.plugins` 在机器人上启用插件，例如 `{"enable_all":false,"plugins":[{"author":"example","name":"assistant"}]}`。启用插件同时启用命令及 EventListener 钩子（`*MessageReceived`、`*NormalMessageReceived`、`*CommandSent`、`NormalMessageResponded`、`PromptPreProcessing` 及 `MessageDeleted` 等平台通知）。按列表顺序分发钩子。使用 `event_bindings[].policy.plugins` 覆盖路由；在路由策略内发送 `"plugins": null` 清除覆盖。聊天自身插件扩展列表仅授权 AI 可调用工具。`list_bot_plugin_registrations` 及 `GET /api/v1/platform/bots/<uuid>/plugin-registrations` 可选取 `route_id`；默认仅列出在那里启用的插件，`include_disabled`（HTTP `?include_disabled=1`）列出所有已安装插件。每个插件的 `event_processors` 将钩子名称映射到 `messaging`（聊天）、`agent` 或 `command`；`plugins: null` 表示 Runtime 无法报告注册项。`PromptPreProcessing` 只适用于聊天，`NormalMessageResponded` 只观察流式回复。

路由诊断（`list_bot_event_route_statuses`、HTTP `POST /api/v1/platform/bots/<uuid>/event-routes/dry-run`）以 `failure_code: "message_policy"` 及 `route:r1: safety.rate-limit` 等原因报告策略丢弃。

路由筛选（`event_bindings[].filters`）为 `{field, operator, value}` 项。操作符：`eq`、`neq`、`contains`、`not_contains`、`starts_with`、`regex`。字段是事件的顶层键；允许 `sender.id` 等点分路径。对于 `message.received`，使用 `message_text`（消息纯文本，无 `text` 字段）、`message_element_types`（`Plain`、`At`、`Image` 等）、`is_at_bot`（布尔值）、`chat_type`（`group` 或 `person`）、`chat_id`、`sender`、`group` 或 `message_chain`。`create_bot`/`update_bot` 拒绝对路由事件不具有的字段筛选，并列出可用字段；筛选未改变的已存路由仍可接受。dry-run 像真实消息一样从 `event_data.message_text` 构建消息，对未知字段报告 `failure_code: "unknown_filter_field"` 而不匹配它。

```
http://<langbot-host>:5300/mcp
```

传输：**可流式 HTTP**（无状态、JSON 响应）。与 Web UI 及 HTTP API 使用相同主机/端口。

## 认证

复用 HTTP API 的 API key。发送以下任一个请求头：

```
X-API-Key: <api-key>
# or
Authorization: Bearer <api-key>
```

接受两类 key：

1. **Web UI key**：在 Web UI（侧边栏 → API Keys）创建，前缀 `lbk_`。密钥仅显示一次；只存其 SHA-256 哈希。每个 key 绑定一个工作区，具有显式范围、状态、可选过期时间及最后使用元数据。key 决定工作区；调用方不能用 `X-Workspace-Id` 切换它。
2. **全局 API key**：在 `data/config.yaml` 的 `api.global_api_key` 下设置。无需登录会话或数据库记录；不需要 `lbk_` 前缀。仅包含一个本地工作区的社区实例接受该 key，SaaS 多工作区运行时禁用。留空即禁用。配置详情见 `langbot-deploy` 技能。

无效、已撤销或过期 key 得到 `401 Unauthorized`。有效 key 的范围不授权工具时得到 `403 Forbidden`。

要检查 key 身份及权限，使用 API key 调用 `GET /api/v1/system/context`。

## 客户端配置

```json
{
  "mcpServers": {
    "langbot": {
      "url": "http://<langbot-host>:5300/mcp",
      "headers": { "X-API-Key": "<api-key>" }
    }
  }
}
```

## 插件权限

插件授权管理使用 `get_plugin_permissions(author, plugin_name)` 及 `revoke_plugin_permissions(author, plugin_name, workspace_operations,
capabilities)`。撤销将授权替换为子集；要求 `resource.manage`。API key MCP 客户端不能确认/新增授权。安装或升级插件后，引导成员在 WebUI 审查待确认权限。
市场 HTTP 安装选项 `auto_confirm_permissions` 由设置向导使用，仍限成员；用 API key 设置它无法授予权限。启用插件安装的迁移使用相同检查。
聊天扩展将 `allowed_platform_tools` 作为模型偏好，而非安装授权。HTTP 契约见 `docs/en/plugin/dev/permissions.mdx`。

## 工作区执行环境

使用 `get_workspace_sandbox(refresh=true)` 检测可选环境及支持的限制控件。`check_workspace_sandbox(e2b)` 进行只读验证，永不创建沙箱。E2B 服务若不公开模板查询，则报告模板未验证；仍允许保存。`set_workspace_sandbox(backend, e2b, limits)` 要求 `workspace.update`，仅应用于新任务，永不创建沙箱。限制可包括 `timeout_sec`、`idle_ttl_sec`、`max_sessions`、`cpus`、`memory_mb`、`pids_limit` 及 `workspace_quota_mb`；仅接受部署上限以内受支持的值。空限制继承默认值。现有任务保留自己的 Box 与限制快照。磁盘配额在命令前后检查，而非连续文件系统配额。

`test_workspace_sandbox(e2b)` 是独立显式操作，创建临时 E2B 沙箱，在其中执行并删除，不保存设置。它占用供应商槽位且可能收费。用户提供其供应商的模板名称或 ID。已存 API key 永不返回；仅在服务 URL 未变化时，空 key 保留先前 key。不要修改 E2B 服务以启用模板查询。

## 工具接口

## 定时任务

定时任务工具只在 MCP API key 选定的工作区内操作。变更任务前使用 `list_schedules`，将其 `schedule_uuid` 传递至 `get_schedule`、`update_schedule`、`pause_schedule`、`resume_schedule`、`archive_schedule`、`delete_schedule` 或 `trigger_schedule`。`preview_schedule` 计算未来触发点，不持久化。`list_schedule_runs` 返回有界运行历史，`cancel_schedule_run` 请求取消一次运行。

`create_schedule` 与 `update_schedule` 接受 `action_spec`，其 `type` 为 `agent`、`workflow`、`bot_message`、`plugin_handler` 或 `box_script`。Box 脚本始终通过已配置 Box Runtime 执行。Box 禁用时拒绝执行，脚本输出投递由 `output_policy` 控制，其 `mode: "bot_target"`，条件为 `always`、`on_failure` 或 `on_non_empty`。MCP 接口特意仅公开工作区级 `schedule.*` 操作。插件拥有的 `schedule.self.*` 操作仍为插件私有。

`create_bot` 要求 `bot_data.name` 和 `bot_data.adapter` 为非空字符串，`bot_data.adapter_config` 为含适配器设置的对象。
对于 `update_pipeline`，编辑前读取当前聊天：`config` 保留省略的顶层部分，并全量替换传入的每一部分，不进行深度合并。提供的部分必须为对象。合并后的配置在持久化前验证；密钥占位符保留已有值。

工作流是消息事件处理器，与智能体、聊天（流水线）、插件处理器及命令处理器并列。使用 `list_workflows` 及 `get_workflow` 检查当前工作区。`create_workflow(workflow_data)` 和 `update_workflow(workflow_uuid, workflow_data)` 要求 `resource.manage`；二者返回保存的定义及验证 `issues`。
传入 `graph` 会替换整个图。`test_workflow(workflow_uuid, text, session_type, graph?)` 要求 `runtime.operate`，返回执行 ID、状态、回复和步骤。未保存的 `graph` 也要求 `resource.manage`，不改变已存工作流。
手动运行不向机器人发送消息；要求显式机器人的节点会失败。
`session_type` 为 `person` 或 `group`。`list_workflow_runs(workflow_uuid, status?)` 及 `get_workflow_run(workflow_uuid, execution_uuid)` 读取已存运行，包括每一步的输入、输出及错误；每类触发（消息、命令、事件、定时任务、webhook、其他处理器调用）的运行也显示于 `get_monitoring_executions`，带 `source: workflow`。`copy_workflow` 创建无密钥副本；机器人仍路由到该工作流时拒绝 `delete_workflow`。
每次改变图、名称或时区的保存均保留版本（最近 50 次）：`list_workflow_versions`、`get_workflow_version(workflow_uuid, version)` 及 `restore_workflow_version`（恢复状态保存为最新版本，因此可撤销）。
图中每个触发器有一个 `start` 节点，其 `config` 即触发器：`{type: message}`（需机器人路由）、
`{type: command, name, aliases, args: [{name, required}], admin_only, bots: "all" | [bot_uuid]}`、
`{type: schedule, cron | every (minutes), bot_uuid, targets: [{type: person|group, id}]}` 在 `workflow_data.timezone` 中求值、`{type: event, events: [one event or pattern]}`（需机器人路由）及
`{type: webhook, bot_uuid}`（保存时生成密钥，回传脱敏值时保留；将 JSON POST 至 `/api/v1/workflows/hooks/<bot_uuid>/<workflow_uuid>/<secret>`）。各 start 进入自身流程；流程及分支可共享后续步骤，但绝不形成环；一个插槽通向一个步骤。用 `{{ step_id.key }}` 引用步骤，或在由多个 start 通向的步骤中用 `{{ trigger.key }}`。
单独的引用在条件中保留其类型：布尔值使用 `is_true`/`is_false`，数字使用 `gt`/`gte`/`lt`/`lte`。
`{type: set, config: {items: [{key, type: text|number|boolean, value}]}}` 命名一个值，以 `{{ memory.run.<key> }}` 读取；在多个分支中用同一个键为一个后续步骤提供数据。`transform` 转换一个值（`mode: map|default|replace|…`）。
`{type: agent, config: {agent: {runner: {id}, runner_config: {<id>: {...}}, allowed_tools: []}, input, deliver: collect|reply, use_history, fields?}}`
运行智能体；`call`（`target_type: agent|chat|workflow|event_processor`、`target_uuid`、`deliver`）使用现有处理器；
`tool`（`tool`、`source`、`source_id`、`params`）使用插件或 MCP 工具。`graph.settings: [{key, type, value}]` 以
`{{ settings.<key> }}` 读取；密钥返回为 `***`，回传时保留。`{type: ask, config: {text, mode: choice|form, options: [{id, label}], fields, timeout}}` 询问用户，按选项 ID 分支，无回答时走 `else`。`{type: operation, config: {operation, params}}` 使用 `get_workflow_options` 列出的操作；添加工作区操作需要成员（API key 无法授权）。任一步骤均可设置 `on_error: continue`。
`{type: loop, config: {items, limit}}` 对每一项（列表、多行文本、JSON 列表或重复次数；最多 500）运行 `each` 分支后的步骤一次，并通过 `{{ loop_id.item }}`/`index` 读取该项；该路径结束后开始下一项，最后一项之后流程在 `else` 分支继续，其中 `{{ loop_id.results }}` 保存每轮最后步骤的产出。一次运行最多 1000 步。`{type: delay, config: {amount, unit: seconds|minutes|hours}}` 等待最多 24 小时（机器人继续处理其他消息；重启丢弃等待中的运行）。
`{type: table, config: {table, action: insert|find|update|delete|count, values, filters: [{column, op, value}], row_id,
order_by, descending, limit}}` 读写工作区数据表；`update`/`delete` 需要 `row_id` 或筛选条件。
使用 `list_workflow_data_tables`、`get_workflow_data_table`、`create_workflow_data_table(name, columns:
[{key, label, type: text|number|boolean|date}])`、`update_workflow_data_table`、`delete_workflow_data_table` 管理表；使用 `list_workflow_data_table_rows(table_uuid, filters?, order_by?)`、`add_workflow_data_table_row`、`update_workflow_data_table_rows` 及 `delete_workflow_data_table_rows` 管理行。限制：100 张表，50 列，10,000 行。
测试运行模拟工具及非 GET 请求，除非设置 `simulate: false`；真实读取数据表，但绝不写入，也不在 `delay` 等待。`workflow.triggers` 从 starts 派生；不要设置它。发送 `/name args` 测试命令。命令 start 不需要机器人路由：命令在路由之前匹配。要使群成员无需 @ 即可发送命令，启用机器人的 `command_settings.group_bypass_respond_rules`。

Slack 快速设置：先创建禁用的 `slack-omni` 机器人草稿，再用用户的 App Configuration 访问/刷新令牌调用 `start_slack_setup`。
选择 `socket_mode=true` 并使用浏览器可访问的 OAuth `redirect_url`，或提供以 `/bots/<bot_uuid>` 结尾的公开 HTTPS `webhook_url`。
轮询 `get_slack_setup_status` 获取 Slack 安装授权 URL；用户必须授权安装。成功后，通过正常机器人更新流程应用返回的 `config`。Socket Mode 还要求单独生成的 `app_token`（`xapp-`，范围 `connections:write`）。绝不记录令牌。
`cancel_slack_setup` 移除临时会话，不删除 Slack 应用。会话 15 分钟后过期，并绑定发起工作区、主体及放置代际。重新开始失败的设置可能创建另一个 Slack 应用；先检查返回的 `app_id`。

工具包装 LangBot 服务层。当前工具（v1）：

`create_pipeline` 和 HTTP `POST /api/v1/pipelines` 保留传入的 `config` 及 `extensions_preferences`；省略 `config` 使用已安装 Runner 默认值。
选择 `ai.runner.id` 永不授予扩展访问权：空 `plugins` 列表加 `enable_all_plugins=false` 拒绝其 AI 可调用工具，但允许所选 Runner。命令与聊天事件钩子改用机器人的插件选择。

| 工具 | 用途 |
| --- | --- |
| `get_system_info` | 版本、发行版、实例 ID |
| `list_bots` / `get_bot` / `create_bot` / `update_bot` / `delete_bot` | 管理消息平台机器人（读取时密钥脱敏）；支持 `message_policy` 及 `command_settings` |
| `list_plugin_commands` | 列出当前工作区已安装插件提供的命令 |
| `list_bot_event_route_statuses` | 检查机器人事件路由运行时状态 |
| `list_plugin_webhooks` | 列出已安装插件 Webhook 组件的公开 URL（`author`、`plugin_name`），用于配置外部系统 |
| `list_plugin_webhook_deliveries` | 已安装插件 webhook 收到的近期请求（`author`、`plugin_name`、可选 `webhook_name`、`status`）：返回状态、错误、耗时、不含凭据的请求预览、插件所发消息、24 小时总计 |
| `list_bot_plugin_registrations` | 检查机器人或路由插件命令及聊天事件钩子 |
| `list_message_upgrade_checks` | 列出消息策略升级检查及迁移报告 |
| `sync_bot_platform_commands` | 同步运行中机器人的平台命令菜单 |
| `list_processors` / `get_processor` / `create_processor` / `update_processor` / `delete_processor` | 管理并列的智能体、聊天、事件处理器与命令处理器类型 |
| `get_processor_metadata` | 发现已安装支持事件的 Runner 组件及提供命令的插件、结构和支持的事件模式。 |
| `list_processor_runs` / `get_processor_run_events` | 读取一个智能体、事件处理器或命令处理器的运行历史及日志；用 `before_id` / `after_sequence` 分页。 |
| `debug_agent` | 执行合成智能体事件（`processor_uuid`、`payload`）；要求 `runtime.operate`。返回最终文本和最多 1000 个执行事件（思考、文本、工具参数/结果）。平台工具使用 Mock；其他已配置工具正常执行。可选 `payload.mock`：`errors`/`results` 以平台工具名为键，`unsupported_apis` 列出不可用平台 API。 |
| `list_pipelines` / `get_pipeline` / `create_pipeline` / `update_pipeline` / `delete_pipeline` | 管理聊天 |
| `list_llm_models` / `get_llm_model` / `list_embedding_models` / `list_asr_models` / `list_tts_models` / `list_model_providers` | 检查模型及供应商 |
| `list_knowledge_bases` / `get_knowledge_base` / `retrieve_knowledge_base` | RAG 知识库（含语义搜索） |
| `list_knowledge_files` / `get_knowledge_document` / `create_knowledge_document` / `edit_knowledge_document` | 查找、读取并更新 LangRAG Markdown 文档 |
| `list_knowledge_document_versions` / `get_knowledge_document_version` | 检查文档历史 |
| `list_mcp_servers` | LangBot 以客户端身份连接的外部 MCP 服务 |
| `list_skills` / `get_skill` | 已安装技能 |
| `list_workflows` / `get_workflow` / `get_workflow_options` / `create_workflow` / `update_workflow` / `copy_workflow` / `delete_workflow` | 管理工作流；`get_workflow_options` 列出图可用步骤类型、平台 action 及操作 |
| `test_workflow` | 测试已保存或未保存图；要求 `runtime.operate`；默认模拟 |
| `list_workflow_runs` / `get_workflow_run` | 工作流已存运行及每步输入、输出和错误 |
| `list_workflow_versions` / `get_workflow_version` / `restore_workflow_version` | 版本历史（最近 50 次保存）及恢复 |
| `list_workflow_data_tables` / `get_workflow_data_table` / `create_workflow_data_table` / `update_workflow_data_table` / `delete_workflow_data_table` | 工作流 `table` 步骤使用的工作区数据表 |
| `list_workflow_data_table_rows` / `add_workflow_data_table_row` / `update_workflow_data_table_rows` / `delete_workflow_data_table_rows` | 读写行；更新及删除需 `row_id` 或筛选条件 |
| `list_schedules` / `get_schedule` / `preview_schedule` | 检查定时任务并预览近期触发点 |
| `create_schedule` / `update_schedule` / `pause_schedule` / `resume_schedule` | 创建并操作定时任务 |
| `archive_schedule` / `delete_schedule` / `trigger_schedule` | 归档、删除或立即运行定时任务 |
| `list_schedule_runs` / `cancel_schedule_run` | 检查并取消定时任务运行 |
| `list_knowledge_engines` / `get_knowledge_creation_schema` / `get_knowledge_retrieval_schema` / `list_knowledge_parsers` | 发现 RAG 配置 |
| `get_pipeline_extensions` / `update_pipeline_extensions` | 读取或完整替换扩展绑定；所有列表及开关必需 |
| `run_pipeline` | 新会话的一轮；要求 `runtime.operate`，执行已配置模型/工具，绝不自动重试结果未知的操作 |
| `get_monitoring_*` 工具 | 有界工作区记录及现有消息/会话详情，各自遵从其 ApplicationAPI 操作结构 |
| `get_monitoring_session_candidates` | 按 `q`（launcher ID、用户 ID 或发言者名称）、`bot_ids` 或 `types` 查找配置目标。结果按机器人及 launcher 聚合成员/话题会话；`total` 计数分页前匹配项。 |
| `get_sandbox_status` / `list_sandbox_sessions` / `list_sandbox_errors` | 读取状态（`resource.view`）、会话/错误（`audit.view`）；托管沙箱准入仍适用 |

变更工具（`create_*`、`update_*`）接受与相应 HTTP API 请求体同样结构的 JSON 对象。变更前用 `list_*` / `get_*` 工具发现资源；标识符是 UUID。读取要求 `resource.view`；变更要求 `resource.manage`。所有服务调用继承 MCP 传输边界认证得到的不可变工作区上下文。
仅在工作区尚无默认聊天时才向 `create_pipeline` 传递 `is_default: true`。

## 使用方法

聊天插件扩展开关仅授权 AI 可调用 Tool 组件；EventListener 钩子及 Command 在机器人上通过 `message_policy.plugins` 启用。在 AI 设置中独立选择 Runner。空扩展允许列表不阻止保存、复制或运行该 Runner。绝不要启用所有插件，或通过将 Runner 所属插件加入允许列表来解决 Runner 问题：那也会授权其其他组件。Runner 插件仍须安装并启用于已认证工作区，且有可用 Plugin Runtime。

1. 获取 API key（Web UI key，或在 config.yaml 设置 `api.global_api_key`）。
2. 将 MCP 客户端指向 `http://<host>:5300/mcp` 并携带 key 请求头。
3. 调用 `get_system_info` 确认连通性。
4. 用 `list_*` 工具发现资源，再按需使用 `get_*` / `create_*` / `update_*` / `delete_*`。

## ChatGPT / Codex 订阅供应商

`list_model_providers` 可能返回 `openai-codex` 请求器。其 OAuth 凭据仅服务端使用，并非供应商 API key。绝不要要求用户将 ChatGPT 访问令牌、刷新令牌或 Codex 认证缓存粘贴到 MCP 工具或模型配置中。

由人通过 LangBot Web UI 的**模型 → 供应商设置**连接或断开订阅。供应商范围的 `/codex/*` 认证路由特意要求浏览器用户会话，既不作为 MCP 工具公开，也不由 LangBot API key 授权。连接后，通过正常供应商/模型流程管理和选择模型。断开连接的供应商必须重新授权；不要静默替换为 API key 计费。

设置、用量限制及个人账户与共享服务的边界见 [ChatGPT / Codex 订阅](../../../dev-docs/CODEX_SUBSCRIPTION.md)。

## 供应商删除

精选 MCP 接口目前可列出供应商，但没有供应商删除工具。在 Web UI 中，**编辑供应商 → 删除**在移除该供应商及全部 LLM、嵌入和重排模型前请求确认。此行为不可逆；绝不要把编辑供应商请求解读为删除授权。

等效 HTTP 操作为 `DELETE /api/v1/provider/providers/{uuid}?cascade=true`，要求认证工作区内的 `resource.manage`。省略 `cascade` 保留现有行为：拒绝删除仍有模型的供应商。Cloud 管理的供应商仍受保护。级联删除也移除已存 Codex 授权状态；不同于断开账户的操作。

## 实现与维护（面向 LangBot 开发者）

- 服务端：`src/langbot/pkg/api/mcp/server.py` 及 `src/langbot/pkg/api/mcp/declarative.py`（FastMCP）。声明式公开表调用 `ApplicationAPI.execute`；仅 Artifact 字节转换仍为协议适配器。
- 挂载：`src/langbot/pkg/api/mcp/mount.py`，Quart 前的 ASGI 分发器，认证 `/mcp` 请求，运行可流式 HTTP 会话管理器。
- 冒烟测试：`tests/manual/mcp_smoke.py`。

> 新增、移除或更改应面向智能体的 ApplicationAPI 操作时，更新显式 MCP 公开表及本技能。MCP 工具接口与 API 必须保持一致（参见 `AGENTS.md`）。

## 常见陷阱

- `/mcp` 是 LangBot 公开的**服务端**。`/api/v1/mcp` 路由属于**客户端**侧（管理 LangBot 连接的外部 MCP 服务）。不要混淆。
- `401` 表示 key 错误、缺失、已撤销、过期，或（对于全局 key）`api.global_api_key` 为空或实例不是 OSS 单例。
- `403` 表示 key 有效，但缺少工具要求的权限。
- 全局 key 在 config.yaml 中为明文；只在可信/内部部署上启用，并通过 HTTPS 提供服务。

## 聊天活动通知

聊天（流水线）`output.misc` 接受 `activity-enabled` 及 `activity-show-source`（均默认 false），以及 `activity-knowledge` 和 `activity-tool`（均默认 true）。类别开关仅控制通知，不控制执行。启用后，流水线在每次 Host 检索/工具执行前依次发通知，包括重复调用。`knowledge-retrieval-hint` 支持 `{name}`；`tool-call-hint` 保留 `{tools}`。空白文字继承工作区语言。启用时活动通知替代旧版 `track-function-calls` 输出，避免重复。UI 公开主开关及三个有条件的子开关；仍支持现有自定义文字。
每次工具调用均显示，包括 AgenticRAG 的 `query_knowledge`。其实际 Host 检索发出独立知识通知；列表操作仅发工具通知。默认通知中工具以 🛠️ 开头，知识检索以 🔍 开头。来源显示包含插件、MCP、原生、技能及平台来源。显式 false 的 activity-enabled 禁用通知；无此键的旧配置保留旧版 track-function-calls 行为。不使用 Host API 的外部智能体操作无法观察。活动通知只在聊天可用。独立智能体与工作流智能体步骤不发送通知；旧版 `config.activity`、`graph.activity` 及 `config.agent.activity` 被忽略。工作流进度使用显式回复步骤。
调试执行追踪仍可用。启用飞书/Lark 流式传输后，通知更新同一张卡片，最终回答替换其进度内容。

## 默认消息路由

`create_bot` 未提供非空 `event_bindings` 时添加两条显式消息路由：私聊（`chat_type eq person`）及群聊（`chat_type eq group` 加 `is_at_bot eq true`）。二者使用工作区默认聊天或首个可用聊天。无聊天时，首次机器人设置创建具有完整默认配置的聊天。通过 `create_agent(kind="pipeline")` 创建聊天也使用该完整默认配置。测试回复前配置已授权模型。

创建时的显式路由保留；`update_bot` 永不自动替换手动路由，包括有意设置的空列表。WebUI 消息模板使用相同的私聊/群聊条件，重复应用时保留现有路由。未提及机器人的群消息不进入聊天。既有宽泛路由仍可能首先匹配；更改成员配置前检查路由顺序及诊断。

## 事件处理器

以 `kind: "event_processor"` 和基本信息创建处理器。没有组件时不支持任何事件。通过 `get_processor_metadata` 发现已安装组件，再用 `update_processor` 传入 `component_ref` 及可选 `parameters`。API 调用方也可在创建实例时提供这些信息。
通过将 `{"processor_uuid": "<instance UUID>", "enabled": true}` 写入机器人的 `plugin_processors` 数组绑定实例。这会替换完整订阅列表；保留希望维持的绑定。不要将插件处理器加入 `event_bindings`，后者仍为互斥的智能体/聊天路由。
每个已启用订阅独立接收已安装 Runner 声明的事件。慢或失败的订阅者不阻止其他订阅者或主路由执行。仅安装不会激活处理器。复用实例会共享配置及运行时状态。独立设置使用独立实例。可选插件行为归入 Runner 配置结构。
对于该类型，`debug_agent` 在 `payload.data` 中接受完整带类型的事件。
EventListener 插件是机器人上的消息生命周期钩子，使用 `message_policy.plugins` 启用；聊天、智能体及命令路由均触发（见上文）。

## 命令处理器

读取并更新机器人上的 `command_settings`。`enabled` 控制命令匹配；`prefixes` 为有序列表，例如 `["/", "!"]`。`builtin` 将系统命令名称映射至 `{enabled, permission}`。已启用系统命令优先于同名插件命令。`plugin_permissions` 将 `author/plugin/command` 映射为 `everyone` 或 `admins`。`denied_reply` 为 `silent` 或 `notice`。在会话监控中授予机器人管理员身份，而非在 `command_settings` 中。`group_bypass_respond_rules`（布尔值）让群成员无需 @ 或唤醒前缀即可发送已注册的系统、插件或工作流命令：此类消息仅跳过群组响应规则（@、前缀、正则、随机）；访问控制、忽略规则、速率限制、内容过滤及命令权限仍适用，未注册 `/xxx` 或普通消息不受影响。新机器人创建时为 `true`；缺少此键的机器人表现为 `false`，`update_bot` 省略此键时保留已存值。永不在 `message_policy.trigger.group-respond-rules.prefix` 中放入命令名或关键词来放行命令：匹配前缀会从消息移除，因此基于文本的工作流条件会失效。更改后，通过 dry-run 确认群内未提及机器人的 `/help` 被匹配。使用 `GET /api/v1/platform/bots/_/builtin-commands` 检查可用系统命令。

Telegram 及 Discord 在适配器元数据中公开 `spec.command_registration`。
将 `command_settings.platform_commands` 设置为 `{"enabled": true, "selected": ["draw"]}`，并设置机器人前缀与处理器绑定。这会替换所有平台命令，包括手动配置命令；禁用注册会清除此前管理的列表。
先保存，再调用 `sync_bot_platform_commands(bot_uuid)`（HTTP：`POST /api/v1/bots/{uuid}/platform-commands/sync`，`resource.manage`）。机器人必须运行。
从 `get_bot` 读取 `platform_command_sync` 及 `platform_command_registration` 获取同步时间、错误及每命令筛选原因。命令列表未变时跳过平台写入。启动及插件安装变化时也执行同步。
Telegram 菜单命令要求机器人前缀包括 `/`；Discord 交互绕过前缀匹配，通过交互 followup 回复。仅处理 `message.received`。

命令处理器（`kind: "command_processor"`）是插件 Command 组件的一个配置实例。使用 `get_processor_metadata` 中 `command_processors` 提供的 `component_ref: "plugin:<author>/<name>"` 创建它，加可选以命令名为键的 `parameters`；每个命令的值对照其 manifest `spec.config` 验证。没有 `spec.config` 的插件获得空配置，行为不变。为同一插件的不同设置创建多个实例，并通过 `command_settings.processors`（`[{"processor_uuid", "enabled"}]`，优先级顺序）按机器人绑定一个。机器人级命令只响应 `message.received`；消息的机器人前缀后第一个词等于已注册命令名时，由该命令处理并跳过插件处理器及聊天或智能体。仅匹配在 `message_policy.plugins` 启用的插件；无命令处理器的已启用插件使用默认命令配置；`enabled: false` 的处理器绑定关闭该插件的命令。命令采用消息本应匹配路由的策略（无路由时为机器人默认策略），触发 `*MessageReceived` 后再触发 `*CommandSent`，并可调用 `context.reply()`，因为入口 Query 已注册。

每次命令执行（来自机器人或调试）都记录为其命令处理器的一次运行：`list_processor_runs` 列出它们，`get_processor_run_events` 为每个命令回复返回一个 `command.output` 事件（`text`、`image_url`、`file_url` 或 `error`）。要调试，调用 `debug_agent`，将 `payload.text` 设置为不含机器人前缀的命令行，例如 `"draw a cat"`；以管理员权限运行一次，绝不在平台回复，返回 `outputs`、`status` 和 `run_id`。

`list_processor_runs` 包含 `created_at_ms`、`started_at_ms` 及 `finished_at_ms`：以 epoch 毫秒计的 Host 生命周期时间。用开始及结束时间计算处理耗时；选择一次运行并调用 `get_processor_run_events` 获取日志与 action 结果。这些时间不是插件内部性能分析数据。

<a id="unified-execution-monitoring"></a>

## 统一执行监控

消息记录读取可通过已连接机器人更新临时 OneBot 图片 URL，而不下载图片。持久化载荷引用共享 URL 目录；刷新覆盖其当前 URL，使已有引用读取新地址。明确识别的 NapCat 连接复用 rkey 直至返回的 TTL 过期（appid 1406 使用 type 10；appid 1407 使用 type 20）。其他 OneBot 实现当原始消息及图片身份可用时，每个 URL 每 30 分钟最多使用标准 `get_msg` 一次。对端断开、来源缺失或 API 不受支持时保持所存 URL 不变；返回 URL 并非永久归档链接。

使用 `get_inflight_executions` 获取当前工作区活跃及近期开始执行的有界快照，包括 `progress_event`。进度是报告的阶段，而非估计完成百分比。UI 使用共享 `GET /api/v1/monitoring/in-flight/stream` SSE 数据源，而非按查看者轮询。

使用 `get_monitoring_executions` 获取执行列表，并通过其旧版 `pipeline_ids` 参数筛选任意处理器类型（智能体、聊天或事件处理器）；摘要使用相同处理器范围。用 `get_monitoring_execution_detail` 搭配 `source=auto` 解析当前列表页之外的运行、消息或事件标识符。详情在 `pages` 中公开 `inputs`、`outputs`（生成内容）、`deliveries`（记录的平台发送）、`events`、`llm_calls`、`tool_calls`、`errors`、`related` 及 `conversation`。独立遵循每个部分的 `has_more` 及 `next_offset`。
先用 `section=overview` 仅加载输入、输出、投递及错误。按需分别请求 `conversation`、`related`、调用及事件；省略 `section` 为现有消费者保留完整追踪响应。
对话历史提供上下文；无显式关联的历史消息不得断言属于选定执行。没有处理器运行的事件使用 `source=event`。所有查询仍限定工作区范围。

监控记录筛选（除 `kind="sessions"` 外）接受 `mode`（`all`、`real`、`debug`）及 `execution_statuses`（规范化执行状态）。它们选择所属执行，而非单个模型/工具调用结果。执行筛选活跃时，未记录执行关联的调用被排除。

会话列表支持 `bot_ids`、`pipeline_ids`、`start_time`、`end_time`、`user_query`、`launcher_id`、`is_active` 及分页。执行状态或真实/调试筛选使用 `get_monitoring_executions`；HTTP `/monitoring/sessions` 拒绝此类筛选。在 HTTP `/monitoring/data` 中，`sessions` 及 `totalCount.sessions` 只使用机器人/聊天/时间筛选；执行筛选适用于其他记录。

### 工作区消息语言

`get_workspace_message_language` 读取当前工作区的后端语言（`workspace.view`）。`set_workspace_message_language(language)` 要求 `workspace.update`；支持值为 `en_US`、`zh_Hans`、`zh_Hant`、`ja_JP`、`es_ES`、`ru_RU`、`th_TH`、`vi_VN`。等效 HTTP 为 GET/PUT `/api/v1/workspaces/current/language`（PUT 请求体：`{"language":"ja_JP"}`）。
API key 的工作区仍具权威性。该设置控制新后端消息及默认机器人通知，与个人 UI 语言无关。
消息策略 `output.misc` 提示字段（及聊天 AI 专用提示）覆盖默认值；空值继承此设置。现有自定义文本及历史日志不重写。

### 工作区默认 LLM 模型

`get_starred_model` 读取工作区范围的收藏。`set_starred_model` 要求 `provider_secret.manage`，替换唯一标星模型；传入 `null` 清除。模型必须属于当前工作区。
`get_default_model` 首先解析收藏，其次仅在 LangBot Models 已启用且工作区所有者绑定 LangBot 账户时解析 Space 向导聊天推荐。返回可空 `uuid`。
新的处理器 LLM 选择器默认值使用此偏好；现有配置不重写。嵌入与重排模型不符合资格。

### 重置机器人会话上下文

仅在用户要求重新开始会话时使用 `reset_session_context(bot_id, session_id)`。要求 `resource.manage`，保留监控记录，并拒绝具有活跃任务的会话。它清除对话 Runner 状态，并从后续模型上下文排除早期转录条目。文件及长期记忆不移除。

## Cloud 套餐平台限制

机器人创建及启用采用与 HTTP 相同的工作区权益策略。即使通过 MCP 或插件调用，也拒绝已禁用平台；不要用 Omni 或旧版别名重试以绕过限制。限定工作区的 HTTP 适配器目录省略已禁用平台。

## LLM 请求诊断

`get_monitoring_records(kind="llm_calls")` 每次调用包含可空 `details`。
读取 `details.timing`、`details.usage` 和 `details.error`，区分供应商延迟、重试等待、缓存/推理 token 及失败。时间值为调用开始后毫秒数；`first_event_ms` 包含推理/控制帧，而 `first_content_ms` 测量首个上游内容增量。
`first_visible_chunk_ms` 可能包含展示的推理，而非仅回答文本。旧记录无详情。不要将总耗时等同于供应商 TTFT。策略优先级及网关请求头行为见 `dev-docs/LLM_REQUEST_POLICY.md`。

`get_llm_model` 还公开可选 `reasoning_capabilities.budget_tokens` 最小/最大边界。数字思考预算使用 `reasoning_config.budget_tokens`，级别为 `enabled`；不要将预算与 effort 级别或原生 thinking 参数组合。现有 Runner 推理覆盖优先。提示词缓存通过模型/调用 `extra_args.prompt_caching` 选择启用；使用 `dev-docs/LLM_REQUEST_POLICY.md` 中记录的供应商专用模式。缓存键是路由提示，不是命中证据；读取实际用量计数。`preparation_ms` 测量请求构造，`preparation_cache_hits` 记录重试准备复用次数。
`transport_setup_ms` 测量托管池获取时间，包括首次使用的 TLS 初始化，而非网络 TTFT。受控请求层测量及其范围见 `dev-docs/LLM_LATENCY_BENCHMARK.md`。

## 调用方拥有的 Artifact

`create_artifact(filename, content_base64, mime_type, ttl_seconds)` 最多上传 10 MiB，并返回不透明 ID 及元数据。用 `get_artifact(artifact_id)` 检查。模型消费优先使用 `read_artifact_content(artifact_id, mode, offset, max_chars,
page_start, page_end)`：它返回有界文本或原生 MCP 图片/PDF 内容。结果截断时继续使用返回的文本/页面偏移。PDF 文本不含视觉内容；`native` 需要支持它的模型，而 `pages` 目前报告不支持。`read_artifact(artifact_id, max_bytes)` 返回原始文件传输用的 base64。给用户使用经认证的 HTTP 下载。限制与模式见 [Artifact API](../../../docs/en/develop/artifacts.mdx)。

读取要求 `resource.view`；写入要求 `resource.manage`。已认证账户或 API key 必须拥有当前工作区中的资产。ID 不是访问授权。此账户 API 不接受插件/运行引用；账户拥有的文件不会通过插件授权或默认模型工具变得可访问。安装拥有的插件操作边界见下文。
Runner 附件工具使用现有运行范围授权及仅 Host 可用的输入引用；验证所有权后可将账户上传通过 `artifact_ids` 传入智能体调试。管理助手此阶段不接受附件。

临时文件默认 24 小时过期（`ttl_seconds`：1 至 604800）。
`retain_artifact` 增加持久保留引用，不扩大访问。
`release_artifact` 移除调用方保留引用，恢复 24 小时宽限期；重复释放不会延长它。`delete_artifact` 拒绝具有保留引用的文件；获得删除授权后先释放。已过期引用不能恢复。
绝不将被拒访问的引用视为允许使用存储键或运行句柄。

运行产出使用独立 ExecutionAPI 路径：`langbot_export_box_files` 注册临时 Artifact，`langbot_read_run_file` 将已导出的 UUID 句柄作为有界结构化内容读取。Runner 代码在以下生产者策略下显式调用 `ctx.commit_run_files`；导出、读取与回复不提交，提交不是默认模型工具。运行结束或 Core 重启后，获授权接收者可通过 `artifact_id` 使用账户 Artifact API。其他账户、key 或运行不获得访问权。`file_id` 保持在其活跃运行内本地有效。提交重试保留接收者之后的释放。
最终化尝试对未提交产出执行有界过期清理；崩溃、清理失败与超时回退至原始 24 小时过期。
批次接受、警告及投递语义参见 [Runner API](../../../docs/en/plugin/dev/apis/agent-run.mdx#box-and-attachments)。不提供运行文件 HTTP 端点。

### 向当前调用方发布生产者产出

仅在被要求为已认证调用方保留该生产者生成文件时，使用 `set_artifact_publication(producer_type, producer_id, enabled=true)`。
`producer_type` 为 `agent`、`pipeline` 或 `event_processor`。服务端选择这个具名账户或 API key 作为接收者；永不在配置或工具参数中传入接收者 ID。现有策略仅能由其接收者变更。
`get_artifact_publication` 读取调用方拥有的策略；
`disable_artifact_publication` 撤销未来提交，包括冻结的旧运行授权。创建或复制生产者并不授权发布。智能体调试与 IM 运行遵循相同显式策略。这些操作对插件及默认模型工具不可用。

设置或禁用策略同时要求 `resource.view` 及 `resource.manage`。接收者需要提交返回的 `artifact_id` 以便后续管理；不存在列表工具。Runner 实现必须将其包含在结果中。

## 固定版本技能资源

使用 `create_skill_resource_artifact(skill_name, revision, path, ttl_seconds=86400)` 注册一个由数据库支撑的不可变技能包文件，无需 Box 或上传。需要 `resource.view` 与 `resource.manage` 两者。随后使用现有 Artifact 元数据、原始读取或结构化读取工具。ID 为创建者私有；保留不共享访问权，释放/GC 不删除技能包。仅文件系统来源不受支持。边界及运行消费者授权见 `docs/en/develop/artifacts.mdx` 及 `dev-docs/architecture/artifacts.md`。不要声称字节传输证明模型理解图片或 PDF。

## LangRAG 文档编辑

使用 `list_knowledge_bases` 及 `list_knowledge_files(kb_uuid)` 识别已完成文件。使用其 `uuid` 作为 `file_id`。新建文档时，在调用 `create_knowledge_document(kb_uuid, name, markdown)` 之前检查是否有匹配文件。

在编辑前立即读取 `get_knowledge_document(kb_uuid, file_id)`。展示提议措辞并取得授权。将返回的 `version` 作为 `expected_version` 传给 `edit_knowledge_document(kb_uuid, file_id, expected_version, old_text, new_text)`。精确复制唯一段落，包括任何空白。如果版本改变或匹配不清晰，重新读取并修改提议。验证返回版本。截断预览或搜索命中无法确定整篇文档。旧版知识库不支持这些编辑。

比较时用 `list_knowledge_document_versions(kb_uuid, file_id)` 及 `get_knowledge_document_version(kb_uuid, file_id, version)`。历史文本只读。

## Artifact 知识文件导入

`add_knowledge_file_artifact(kb_uuid, artifact_id, parser_plugin_id=None)` 索引经授权的账户自有 Artifact，并返回现有摄入任务 ID。创建知识文件业务引用而不重新上传字节。此路径不接受技能来源及运行拥有的文件。删除知识文件/知识库只释放自身持有者；另一个持有者仍保护字节。
MCP 保持账户/API key 授权，不冒充插件。

插件通过显式授予的工作区 `artifact.create/get/read/read_content/retain/release/delete` 操作访问独立的安装拥有资产。不要用账户 MCP 工具为被拒绝的插件调用回退。发布及技能来源操作仍仅限账户；`artifact.*` 不是有效插件通配符，因为包含这些被排除的操作。256 KiB RPC 封装及兼容性规则见本地化工作区 API 文档。

用 `list_message_upgrade_checks` 检查待处理消息策略升级，用 `list_bot_event_route_statuses` 获取每路由 24 小时计数。升级操作及确认是管理员决策：在 `/api/v1/platform/bots/_/upgrade-checks` 下，GET 列出项目及报告；POST `action` 携带 `{id,action}`，`confirm` 携带 `{id}`，或无请求体的 `confirm-all`。MCP 仅公开读取操作。执行监控中，通过 `ai`、`command`、`plugin` 或 `policy` 筛选 `handling`；检查 `policy_layer`、`policy_item`、`command_kind`、`command_name`、`command_denied` 及 `hook`。回复格式化 action 显示于输入事件 `metadata.policy_events`。

### 工作流进度

活动通知仅在聊天中可用（`output.misc`）。工作流智能体节点不发活动通知。旧版 `graph.activity` 及 `node.config.agent.activity` 字段被忽略。当工作流应报告进度时，使用显式回复步骤；检查执行记录获取内部工具与知识搜索详情。工作流调用聊天时，该聊天使用自身活动设置。
