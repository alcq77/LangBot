# 机器人消息策略与消息生命周期

状态：已在 `feat/message-policy`（PR #2966）实现。用户文档：`docs/*/usage/platforms/readme.mdx`（机器人）、`docs/*/plugin/dev/apis/pipeline-events.mdx`（消息生命周期事件）。

AI 相关设置（触发、安全、通用输出）和插件启用原先位于各流水线内部，因此对路由到 Agent 的机器人或机器人级命令不起作用。现在位于机器人上，并通过 Chat、Agent 及命令投递共同调用的一个策略运行时执行。面向用户的文案中流水线称为 **Chat**；标识符保留 `pipeline`（表名、HTTP 路径、MCP 工具名、SDK 名称、`target_type: "pipeline"`、`messaging` 处理器值）。

## 存储

- `bots.message_policy`（JSON）使用旧流水线键名：`trigger`（`group-respond-rules`、`access-control`、`ignore-rules`、`message-aggregation`、`misc.combine-quote-message`）、`safety`（`content-filter`、`rate-limit`）、`output`（`long-text-processing`、`force-delay`、`misc.*` 通用项）及 `plugins`（`{enable_all, plugins: [{author, name}]}`）。Schema、默认值及验证：`pkg/message_policy/schema.py`。
- 每个 `event_bindings[]` 条目可携带 `policy`，作为在机器人策略上合并的部分覆盖（`resolve_policy`）。仅 `message.received` 使用它。
- 保存机器人：省略路由 `policy`（或 `policy.plugins`）时保留已存储值；显式 `null` 删除它（`retain_plugin_selection`）。因此旧 WebUI/客户端无法清除已迁移的覆盖。
- 新增旧版没有的开关：`trigger.group-respond-rules.enabled`、`safety.rate-limit.enabled`。`neutral_policy()`（允许一切、不改变任何内容）依赖它们。
- Chat 配置保留 AI 专属输出（`remove-think`、活动可视化开关及提示、旧版 `track-function-calls`、工具调用/Runner 提示、Cloud `daily-message-quota-exceeded` 提示），移除已转移的键。接受旧客户端向流水线 API 提交的 `trigger` / `safety` / 已转移 `output` 键，但丢弃这些键（`split_legacy_config`）。迁移、旧版导入及流水线 API 使用同一转换函数。

## 运行时

Chat Runner 失败遵循 `output.misc.exception-handling`。`show-error` 返回实际错误的第一行，对凭据及端点 URL 脱敏；`hide` 不发送回复。此前两者均发送固定提示。默认 `show-hint` 行为不变。隐藏回复不会抑制监控中的失败原因或执行时间线。

- `MessagePolicyManager`（`ap.message_policy_mgr`）为每个（Workspace、机器人、路由 ID）编译一个 `MessagePolicyRuntime`，并缓存到机器人实体发生变更为止（`invalidate_bot`）。长文本、内容过滤和速率限制在编译时构造内部状态，因此需要编译运行时，而非仅重写 `query.pipeline_config`。速率限制器由应用共享；其计数器以会话为键。
- `bind_query` 将运行时附加到入口 Query，并在旧键下将有效策略覆盖到 `query.pipeline_config`（`overlay_policy`），使读取这些旧键的旧插件继续工作。路由 ID 在 `query.variables['_message_route_id']` 中传递；当缺失时，该机器人指向同一流水线的首条路由提供覆盖。
- 调用位置：
  - **Chat**：原有阶段（`GroupRespondRuleCheckStage`、`BanSessionCheckStage`、内容过滤器、速率限制、长文本、`ResponseBackStage`）保留原位置与顺序，并委托运行时。流水线命令阶段已移除。
  - **命令**（`RuntimeBot._try_handle_plugin_command`、`_run_workflow_command`）：均经过 `RuntimeBot._admit_command`，执行前调用 `admit(skip_group_rules=...)`；输出使用 `send_command_reply()`。`skip_group_rules` 来自 `command.permissions.commands_bypass_group_rules(command_settings)`（`group_bypass_respond_rules`；缺失 = 关闭，创建新机器人时为 `true`），`bot.routes.preview` 也使用它。它仅跳过群组响应规则；访问控制、忽略规则、速率限制、内容过滤和命令权限仍生效。此类命令运行时记录的路由追踪携带 `group_rules: "bypassed_by_command"`。
  - **Agent**：派发前 `admit()`；`ReplyStreamSession` 和 `event_reply` 平台工具应用出站部分。非流式：出站过滤、长文本、延迟、@发送者、引用。流式：仅延迟、@发送者、引用。主动 `send_message` 不受影响。
  - **Workflow**：`RuntimeBot._admit_normal_message` 与 Agent 派发共享准入及普通消息 hook。准入持续到工作流结束。`reply_message` 节点先发出 `NormalMessageResponded`，与 Agent 路径一样，使插件能够重写或抑制回复，然后按有效路由策略准备消息链并投递。`send_message` 节点以另一对话为目标，绕过回复策略。
  - **插件处理器**（机器人订阅）跳过入站拦截；其回复使用相同的出站部分。
  - **调试聊天**使用 `neutral_runtime()`。
- 丢弃记录含 `failure_code: "message_policy"` 和例如 `route:r1: safety.rate-limit` 的原因（`drop_reason`）；监控将其显示为忽略并附原因，路由试运行（`POST /api/v1/platform/bots/<uuid>/event-routes/dry-run`）可预览它们。
- 路由过滤字段有一个唯一事实来源，即 `platform/botmgr.py` 中的 `RuntimeBot.route_filter_fields(event_pattern)`：模式匹配事件的 SDK 事件模型字段（`*` / `group.*` 时取并集）加上 `_augment_event_data` 添加的虚拟字段（`ROUTE_VIRTUAL_FIELDS`：`message_text`、`message_element_types`、`is_at_bot`、`chat_type`）。`unknown_filter_fields` 检查每个过滤路径的第一部分。`bot.create` / `bot.update` / `bot.routes.bind` 拒绝未知字段，除非该 ID 的已存储路由具有完全相同的过滤条件（旧数据保持可写）。试运行在增强之前从 `message_text` 构造 `message_chain`，以 `strict_fields=True` 评估，并报告 `failure_code: "unknown_filter_field"`；运行时路由不变（未知字段永不匹配 `eq`）。`operation_docs.ROUTE_FILTER_GUIDE` 记录字段及运算符；`tests/unit_tests/api/test_route_filter_docs.py` 保持其同步。

## 消息生命周期（`message.received`）

```text
RuntimeBot._begin_message
  select route (compute only)
  QueryPool.add_query(enqueue=False)          one Query per message, registered in the pool
  message_policy_mgr.bind_query
  platform notifications (MessageReceived, observe only)
  *MessageReceived                            prevent_default ends the message
  permitted system or plugin command?  admit → *CommandSent → execute → outbound
  else             admit → Chat stage chain | Agent → outbound
```

- `*MessageReceived` 在机器人入口、群组响应规则之前触发一次，包括被路由规则丢弃的消息，以及启用聚合时的每条原始消息。直接进入流水线的 Query（`pipeline.run`、适配器入队的 Query）在流水线回退路径触发它；`_message_received_dispatched` 防止再次派发。
- 命令在路由规则之前匹配“前缀 + 已注册命令名”，使用消息原本会匹配的路由策略（无匹配则机器人默认策略），不聚合。在群组中，如果 `command_settings.group_bypass_respond_rules` 开启，则跳过策略中的群组响应规则；未注册的 `/xxx` 仍须满足这些规则。hook 与命令共享入口 Query，因此 `reply()`、`get_bot_uuid()` 和 Query 变量可正常使用。
- 带 `spec.runner` 的 Command 仅在 Chat 或 Agent 路由选中了具有相同插件所有者与本地名称的可用 Runner 时，才进入有效列表。每次命令查找在当前 Workspace 中解析一次。名称优先级判定前先过滤，防止非活动组件遮蔽其他插件。预览使用相同的已选路由。不经路由的旧版流水线调用不能调用限定作用域的处理器。平台菜单同步没有消息路由，因此省略它们。
- 已启用的系统名称与别名优先于插件名称。按发送者（`person_<id>`）检查权限，包括群组中。静默拒绝结束主路由，不回复；处理器订阅仍接收事件。通知模式回复但不执行命令。`/help` 使用相同的胜出处理器及权限检查。
- `*NormalMessageReceived` 和 `NormalMessageResponded` 像以前一样在 Chat 阶段链以及 Agent 派发前后运行。`PromptPreProcessing` 仅用于 Chat。流式回复时，`NormalMessageResponded` 仅作为通知。
- 平台通知（`MessageDeleted`、`GroupMemberJoined` 等，通过 `_eba_event_to_plugin_event`）发送给已启用插件，只允许观察。产生事件的适配器：`dev-docs/event-based-agents/adapters/00-index.md`。

## 插件启用

- `message_policy.plugins` 确定哪些插件接收 hook 及哪些插件的命令可匹配（`enabled_plugins`）。`None` 表示全部。顺序即派发顺序。
- Chat 扩展列表仅授权 AI 可调用工具。例外：没有机器人策略的 Query（调试聊天、`pipeline.run`）绑定中性策略，像之前一样使用 Chat 的插件列表处理 hook。
- 命令处理器（`command_settings.processors`）仅携带各机器人的命令配置；WebUI 在机器人 Plugins 标签页的插件行中以 **Command settings（命令设置）** 编辑。已启用插件若无处理器，则使用默认配置；旧版绑定且带 `enabled: false` 的处理器仍禁用该插件命令。插件共享命令名称时，有效插件列表的顺序（与 hook 派发顺序相同）决定胜出者；使用 `enable_all` 时采用 Runtime 命令列表顺序。WebUI 写入选择时，保持 `plugins` 按列表顺序排序。
- `GET /api/v1/platform/bots/<uuid>/plugin-registrations[?route_id=&include_disabled=1]` / MCP `list_bot_plugin_registrations` 返回每个插件的命令、事件及 `event_processors`（hook → `messaging` / `agent` / `command`）。

## 可选 Runner 会话命令

对于私聊消息，选中的 Chat 或 Agent 绑定仅为显式配置过的发送者提供其 Runner 清单中声明的命令。机器人插件选择、命令优先级、权限和准入仍适用。发现及预览仅检查声明。帮助也查询所选模型的设置。会话控制仅在匹配的路由内部有效，不会发布为全局平台命令。

一次查找即可为限定作用域的 Command 和会话控制解析所选 Runner。预览、帮助及执行采用相同的优先级与权限规则。拒绝永不提升低优先级处理器。如果插件为同一 Runner 声明同一会话操作的 Command，或声明无 Runner 作用域的该 Command，SDK 会拒绝该插件。如果旧运行时同时提供两者，则对符合条件的调用者优先使用会话处理器。

普通 Command 接收 `ExecuteContext`。会话控制在可信绑定上使用 `Runner.manage_session()`。SDK 定义设置键。帮助与验证取已声明命令和所选模型的 `describe` 响应的交集。服务商特定的转换及回读留在 Runner 内。

Host 从与下一轮使用的相同入口 Query 或平台事件中推导 actor、机器人、Workspace 和对话。它通过现有调用传输发送 `RunnerContext.session_control`，不包含工具，且仅包含对话快照。Runner 验证访问并返回带类型的回复。Host 在回复前将选择及其引用在同一事务中持久化。普通轮次读取同一个对话状态。Host 从不解释厂商线程 ID。

选择加入的绑定在单个 Host 进程中按稳定聊天、Workspace、机器人、绑定、Runner 和线程实施独占准入。重叠输入收到忙碌回复。其他绑定仍可使用引导能力。此设计面向专用 Host，不提供跨 worker 的分布式协调。并发外部客户端仍必须由各 Runner 自行处理。

## SDK 与兼容性

- SDK 按 Host 传入的插件列表顺序派发事件，跳过没有该事件处理器的插件；Runtime 报告各插件的事件/命令注册情况。
- Core 仍锁定已发布的 `langbot-plugin`。在缺少注册查询动作的 Runtime 上，API 返回 `plugins: null`，WebUI 将 hook 显示为未知；派发回退到旧行为。新增 plugin→host 字段遵循 Host 选择加入规则。

## 迁移

| 修订 | 变更 | 降级 |
| --- | --- | --- |
| `0057_bot_command_settings` | 机器人 `command_settings` | 删除列 |
| `0058_platform_command_sync` | 平台命令菜单同步状态 | 删除列 |
| `0059_bot_message_policy` | 将触发/安全/通用输出转移至 `bots.message_policy`；现有机器人获得中性策略，每条指向流水线的路由获得该流水线原有设置的覆盖；迁移键逐字备份到 `legacy_pipelines.message_policy_backup` | 将备份恢复到流水线配置 |
| `0060_bot_plugin_selection` | 机器人插件选择 = 所路由流水线的选择并集（任何一条启用全部 ⇒ 启用全部）；流水线设置不同的路由获得路由覆盖；绑定命令的插件加入选择 | 移除选择 |

新机器人使用此前新流水线拥有的默认值（`default_policy()`），启用所有插件。

## 监控与升级检查

`message.received` 入站元数据将所选 `binding_id` 与结果关联。系统命令使用 `builtin:<name>` 作为 `route_ref`，`builtin_command:<name>` 作为 `handled_by`。权限检查记录 `command_permission_denied`、`command_kind` 和 `denied_reply`；静默拒绝直接结束入站，不转发命令。消费消息的 hook 归因于 `plugin:<author>/<name>`。策略决策标识 `policy_layer`（`bot` 或 `route`）及 `policy_item`。执行详情中的输入事件元数据含 `policy_events`：输出条目仅携带动作（含策略的 `long_text`、含毫秒数的 `delay`、`at`、`quote`、`outbound_block`）。路由状态包含来自入站日志的 `counts_24h`，涵盖 `ai`、`command`、`plugin` 和 `policy` 计数。

`GET /api/v1/platform/bots/_/upgrade-checks` 需要 `RESOURCE_VIEW`。`items` 包含稳定的 `id`、`code`、`params`、`actions` 和 `confirmed`。可能的代码为 `command_prefix_changed`、`plugin_command_collision`、`command_admin_missing`、`command_plugin_enabled`、`equivalent_route_policies` 和 `chat_settings_moved`。`reports` 记录来自 Workspace 元数据的原始前缀、已迁移路由及新增命令插件。向同一路径下的 `action`（`id`、`action`）、`confirm`（`id`）或 `confirm-all` 发起 `POST` 需要 `RESOURCE_MANAGE`。每次确认归属认证后的 Workspace。提升策略时，每条匹配消息的路由（包括禁用规则）都必须保留其有效策略。命令回退发生变更时显示为 `changes_unrouted_commands`；过期动作返回 409 `policy_promotion_not_equivalent`。`uninstall_essential` 将普通带隔离保护的 `plugin.delete` 任务入队（保留插件数据），并返回其 `task_id`。

## 已知限制

- `PromptPreProcessing` 对 Agent 或 Workflow 不触发。手动工作流运行没有机器人策略。
- `NormalMessageResponded` 无法重写流式回复。
- Discord 和 Lark 上的原生流式输出无法渲染第一帧的 @发送者 / 引用（`adapters/00-index.md`）。
- 调试聊天无法预览长文本、@发送者及其他出站效果。
- Cloud 每日消息配额仍仅在 Chat 阶段链中强制执行（与 master 相同）。

### 工作流活动通知

活动通知仅在 Chat 输出设置中配置。独立 Agent 和工作流 Agent 节点不发出通知；旧版 `config.activity`、`graph.activity` 和 `config.agent.activity` 被忽略。工作流进度使用显式回复步骤。调用 Chat 的工作流使用该 Chat 自己的设置。飞书/Lark 流式进度使用 `reply_progress` 更新答案卡片，而非创建普通回复消息。

现有 HTTP 工作流创建/更新/测试和 MCP 工具原样携带 graph。Workspace `workflow.test` 使用同一服务。不新增操作、权限、SDK proxy 或 CLI 命令；插件/助手/CLI 客户端保留现有工作流暴露方式，并可通过其采用的传输方式传递 graph 设置。
