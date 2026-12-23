# 插件处理消息监控

状态：已实现（LANG-320）。所属代码：`pkg/pipeline/monitoring_helper.py`、`pkg/plugin/handler.py`。

## 问题

EventListener 能通过 `prevent_default()` 接管消息，并经
`ctx.reply`、`self.plugin.send_message` 及 `self.plugin.invoke_llm` 回复。
变更以前，即使没有发生运行，用户消息也会将流水线 Runner 记录为 `runner_name`；插件回复及发送失败未记录，插件级 LLM 调用导致监控写入器崩溃（`'Query' object has no attribute 'launcher_type'`）。

## 契约

`monitoring_messages.handled_by`（迁移 `0045_monitoring_handled_by`，可空，已索引）：

| 值 | 含义 |
| --- | --- |
| `runner:<runner_id>` | 流水线将消息交给其 Runner。 |
| `plugin:<author>/<name>` | 该插件阻止默认处理。 |
| `plugin:unknown` | 某个插件阻止默认处理，但 Runtime 无法说明哪个。 |
| `filtered:<StageName>` | 流水线规则阶段丢弃消息（LANG-342），见下文。 |
| `NULL` | 旧版行，或未记录停止原因的消息。 |

规则阶段丢弃（`monitoring_helper.py` 中的 `FILTER_STAGES`）：`BanSessionCheckStage`（访问控制）、`GroupRespondRuleCheckStage`（群回复规则）、`PreContentFilterStage`（忽略规则、敏感词）、`PostContentFilterStage`（输出过滤）及 `RequireRateLimitOccupancy`（速率限制）。
其中一个返回 `INTERRUPT` 时，`RuntimePipeline._execute_from_stage` 记录阶段日志，且若还没有处理者记录，则标记 `filtered:<StageName>`。
`finish_query()` 写入该值并清空 `runner_name`。
WebUI 在执行记录行及详情中将其呈现为“被流水线停止 · <rule>”徽标。

写入器：

- `mark_handled_by()` / `mark_plugin_handled()` 将值保留于 Query 变量
  `_monitoring_handled_by`。`MonitoringHelper.finish_query()` 将其写入用户消息。插件处理时还清空 `runner_name`。
- `REPLY_MESSAGE` 将每个 `ctx.reply` 记录为以用户消息为父项的 `assistant` 行。
  失败时将该行标为 `error`，附加 `PluginReplyError`，然后原样重新抛出。
- `SEND_MESSAGE` 在会话 `<target_type>_<target_id>` 中记录 `assistant` 行。
  失败记录 `PluginSendError`。来源可解析时，该行关联触发消息。
- 插件级 `INVOKE_LLM` / `INVOKE_LLM_STREAM` 在 Host 构建的、以插件标记（`_monitoring_plugin`）的 Query 上运行。
  来源可解析时，`attribute_to_origin()` 只复制监控标识（机器人、流水线、会话、消息 ID），绝不复制流水线配置或资源。`details.plugin` 标识调用方。

监控写入绝不改变交付：记录错误仅记入日志并吞掉。

## 归因来源与兼容性

- **谁阻止默认处理**：Plugin Runtime 为首个设置标记的插件向
  `response_sources` 添加 `prevent_default` 条目。旧 Runtime 不执行此操作，因此只有一个已触发插件时归因于它，其他情形为 `plugin:unknown`。回复来源归因忽略新类型。
- **插件操作的来源**：Execution 输入采用 `extra='forbid'`，所以新载荷字段绝不能到达未声明它的 Host。
  Host 在发出的 EventContext（`PluginRuntimeConnector.emit_event`）中添加 `origin_attribution: true`，从而按事件选择加入。
  只有此时 SDK worker 才在插件级 `invoke_llm`、`invoke_llm_stream` 与 `send_message` 中中继 `origin_query_uuid`，且仅在处理器运行期间。
  `ExecutionModelInput` / `ExecutionSendInput` 接受该可选字段。Host 通过 `_resolve_query` 解析它，即仅限调用方自身 Workspace 代次内活跃 Query。
  仅用于归因，绝不用于授权。

## Webhook 交付、主动发送及命令回复（LANG-902）

所属代码：`pkg/plugin/connector.py`（`_record_webhook_delivery`）、`pkg/plugin/webhook_ingress.py`、
`pkg/message_policy/runtime.py`（`send_command_reply`）、`MonitoringHelper.record_command_reply`。

- **Webhook 交付。** 每个解析至 Workspace 安装的公开请求（包括插件禁用、超时及处理器失败）成为一条 `event_log` 行：
  `event_type='plugin.webhook.received'`、`source='plugin_webhook'`、`event_id='webhook:<uuid>'`、
  `subject_id='<author>/<name>'`。
  `metadata_json` 保存 `status`（调用方得到小于 400 的状态时为 `completed`，否则 `failed`）、`handled_by='plugin:<author>/<name>'`、`webhook_name`、`method`、`path`、`response_status`（LangBot 返回的状态）、`error_code`、`reason`、`duration_ms`、字节计数及仅一条路由的 `routes` 条目，包含 `target_type='plugin'`，故现有事件分支以 `handling='plugin'` 列出它。
  `input_json` 为 `webhook_request_preview()`：仅允许名单内请求头（不得有包含 auth/token/secret/signature/key/cookie 的头部）、值已遮蔽的查询参数名称，以及截断至 4 KB 的文本请求体。
  未知安装、`413` 及 `429` 不存储（洪泛不得变成写入）；它们获得按键每分钟最多一条警告日志。
  SDK Runtime 为 `webhook_handler_failed` 添加 `error_detail`（`<Exception>: <message>`，500 字符）；Core 将其保留于 `reason`，绝不返回给调用方。旧 Runtime 省略它，旧 Core 忽略它。
- **Webhook 期间发送。** SDK 随 `send_message` 不发送 Webhook 标识。交付运行时，`WebhookDeliveryTracker` 按安装持有其 ID；无来源 Query 的发送仅在该安装恰好有一个在途交付时，将该交付作为父项（`parent_message_id`）。并发或后台发送保持未归因。
- **主动发送。** 无父项的插件 `assistant` 行作为独立执行列出（`proactive_send: true`）；除此之外流水线分支仍排除助手行。
- **命令回复。** `send_command_reply` 将每条回复（系统、插件、工作流命令、权限提示、`CommandSent` 拦截）记录为 `assistant` 行，其 `handled_by` 为
  `command:<name>`（或拦截插件），`parent_message_id` 等于追踪中的入站 `event_id`；针对命令处理器还记录命令 `run_id`。
  事件详情交付包含以该事件为父项的行，这些行不再使其事件在列表中隐藏。
- **日志。** 每次交付一条 `Plugin webhook delivery=...` 日志（info、失败时 warning），每次插件 `send_message` 一条
  `Plugin send plugin=... target=... origin=... result=...` 日志；均不含请求/响应体或请求头值。
- **读 API。** Workspace 操作 `plugin.webhooks.deliveries`（读、暴露 `assistant`、HTTP
  `GET /api/v1/plugins/<author>/<name>/webhooks/deliveries`、MCP `list_plugin_webhook_deliveries`）返回近期交付及其发送情况和每 Webhook 24 小时总量。不向插件暴露。
