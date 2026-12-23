# 机器人对话中的定时任务

状态：第 1 阶段（LANG-781，分支 `feat/workflow`）。第 2 阶段是前端。第 3 阶段添加对话提醒（`schedule.reminder.*` Workspace 操作和 `/remind`）。

定时任务即“在这个时间，让机器人主动在此聊天中做某件事”。到期时，它通过机器人以系统事件进入对话，复用机器人的路由、消息策略、会话记录与监控，而非绕过这些机制。

## 动作

```json
{
  "type": "conversation",
  "bot_uuid": "…",
  "target": {"target_type": "group|person", "target_id": "…"},
  "processor": {"mode": "route"} | {"mode": "agent", "agent_uuid": "…"},
  "instruction": "what to do when due",
  "allow_skip": true
}
```

- `schedule.create` / `schedule.update` 验证规格并检查机器人是否存在；在 `agent` 模式下也检查 Agent 是否存在。失败时 HTTP 返回 400 `invalid_input`。
- `instruction_author`（`member` | `agent` | `end_user`）由服务根据调用者设置，绝不从输入获取：账号、API 密钥和系统均视为 `member`，插件和处理器视为 `agent`，公开机器人视为 `end_user`。
- 未指定 `timezone` 的任务使用 Workspace 时区（`i18n/workspace.py` 的 `get_workspace_timezone`，默认 UTC）。

代码：`schedule/schemas.py`（`ConversationActionSpec`）、`agent/schedule_event.py`（事件）、`platform/schedule_conversation.py`（执行器）、`platform/schedule_delivery.py`（投递）、`agent/runner/pipeline_entry.py`（Chat 入口）。

## 执行路径

1. **事件。** `build_schedule_event` 构造 `AgentEventEnvelope`，设置 `event_type='schedule.triggered'`、`source='scheduler'`、`conversation_id='{target_type}_{target_id}'`（真实聊天使用的 ID，见 `RuntimeBot._infer_reply_target`）、目标机器人、`system` actor、**空输入**，并将 `delivery.reply_target` 冻结为目标。
2. **上下文。** 可信 `ExecutionContext` 来自 Workspace 执行绑定（`ScheduleDeliveryService._execution_context`，主体 `SYSTEM`）。
3. **处理器。**
   - `route`：使用机器人的 `message.received` 路由对该对话的消息形态探测进行评估（`diagnose_eba_event_binding`），因此 `chat_type` 等路由过滤器生效。
     - Agent / 事件处理器：通过编排器运行，使用与平台事件相同的绑定投影（`_agent_product_to_binding`）。
     - Chat（Pipeline）：新增系统事件入口。`build_pipeline_query` 根据 Chat 存储的配置（Runner 配置、人设提示词、扩展偏好、工具）构造 Query 视图。同一辅助函数现也用于重试/恢复。入站阶段（触发规则、速率限制、输入过滤器）和插件入站 hook 不运行。
     - Workflow：以 `route_processor_unsupported` 跳过（工作流有自己的定时启动）。
     - 丢弃或无路由：以 `no_route` 跳过。
   - `agent`：指定 Agent，不使用路由。
4. **访问控制。** 解析匹配路由的策略（`message_policy_mgr.get_runtime`）。若对话被其访问控制阻止，则以 `session_banned` 跳过。
5. **结果。**
   - Agent 运行台账将 `run.cancelled` 和带 `code='cancelled'` 的 `run.failed` 均视为取消。对话及隔离 Agent 任务保留 Agent 运行 ID，将状态记录为 `cancelled` 并设置 `status_reason='runner_cancelled'`，丢弃待处理输出。调度器不重试该次尝试，也不会将其作为熔断器的一次失败。工具已经发送的消息仍保持已投递。
   - 空输出或 `[NO_REPLY]`（移除 `<think>` 后）：`completed`，`status_reason='agent_skipped'`，不发送任何内容。即使 `allow_skip` 为 false，也尊重 `[NO_REPLY]`，因此不会向用户发送字面令牌；`allow_skip` 只控制是否告知 Runner 可以跳过。
   - Agent 自己已通过发送工具发送的文本不再重复发送（`agent_sent`）。
   - 否则投递文本（见下文）。
   - 机器人不存在：`bot_not_found`（失败，永久性）。机器人已禁用：`bot_disabled`（跳过）。机器人未运行：`bot_not_running`（暂时性）。
6. **投递**（`ScheduleDeliveryService.deliver`，与 `bot_message` 共用）：
   - 在不含发送者的极简 Query 上通过 `prepare_reply_chain` 执行出站消息策略（内容过滤、长文本、强制延迟），因此不 @ 提及或引用任何内容。内容过滤阻止时，以 `outbound_blocked` 跳过运行。
   - 通过机器人发送。
   - 监控系统在会话 `group_x` / `person_x`（原为 `group:x`）中获得助手消息。处理器 = Agent/Chat，`handled_by='scheduler'`。
   - 会话记录在该对话中获得一条助手消息，含 `metadata={'source': 'scheduler', 'schedule_run_uuid': …}`。因此下一条用户消息的 `history_page` / Chat 历史包含该消息。

编排器跳过这些运行自身的助手会话记录写入（`adapter_context['_host_writes_transcript']`）。这样 `[NO_REPLY]` 或被过滤的答案不会进入历史；只有实际投递的内容进入历史。

## 事件数据

```json
{
  "schedule": {"task_uuid", "run_uuid", "name", "source": "schedule|manual|…", "origin_task_uuid", "trigger_depth"},
  "trigger": {"scheduled_for": "2026-12-02T07:00:00+08:00", "fired_at": "…", "late_seconds": 0,
              "description": "2026-12-02 07:00 (Wednesday, Asia/Shanghai)"},
  "now": {"local": "…+08:00", "timezone": "Asia/Shanghai", "weekday": "Wednesday"},
  "instruction": "…",
  "instruction_author": "member",
  "allow_skip": true
}
```

触发事件本身记录在事件日志中（`journal.write_event_log`），而不是会话记录条目。Runner 将每个会话记录条目转换为模型消息，已发布的 LocalAgent 版本不会过滤条目类型。因此非消息的会话记录行会作为畸形轮次到达模型。

## Runner 时区

`RunnerContext.runtime.metadata.timezone` 为每次运行携带 Workspace 时区。`metadata` 是自由形式的 dict，所以旧 Runner 忽略它，而旧 Host 直接省略它。这遵循插件↔Core 兼容性规则（不增加必填字段）。

LocalAgent 0.2.17：
- 日期依据显示带时区及 UTC 偏移的本地日期和时间（Host 不发送时区时为 UTC）。
- `schedule.triggered` 获得固定 system 段：当前本地时间、任务及“直接对用户说话；如果现在不应打扰他们，只输出 [NO_REPLY]”（跳过条款仅在 `allow_skip` 时提供）。
- `member` 指令属于开发者指令（system）。`agent` / `end_user` 指令仍留在“作为数据处理”的事件消息中，system 段也对此进行说明。
- 日期依据段补充：仅在提醒工具调用成功后承诺提醒。

### 外部 Runner 输入

Dify、Coze、n8n、DashScope、Tbox、DeerFlow、Langflow、WeKnora 和 Multica 将字面的定时指令传给服务商。显式文本优先。若输入除此之外为空，固定的 MCP 内容随指令一同传递。Multica 将定时文本作为任务数据处理，并跳过聊天命令及 issue 快捷操作。

在 SDK 0.7.37 及以后版本，这些插件使用 `ctx.get_scheduled_task()`。如果未返回任务，它们绝不从原始事件恢复指令或定时身份。对于没有此方法的旧版 SDK，每个独立软件包在使用指令之前检查调度器触发器、来源、actor、尝试 ID、任务模式及作者。

对于 Dify、Coze 和 n8n，`user-id-source=legacy-session` 优先使用现有 launcher。没有 launcher 的定时对话，在正常安装作用域下使用 Host 的 `delivery.reply_target`（群组或个人）。没有上述任何一种身份的隔离任务在此模式下仍失败。默认发送者策略不变。

## 旧版动作

- 带 `response_delivery.mode='bot_target'`（条件 `always` / `on_non_empty`）的 `agent` 现在执行时作为 `mode=agent` 的 `conversation` 任务运行。无需数据迁移：旧行继续工作，语义在一处变更。`on_non_empty` 映射至 `allow_skip`。
- 带 `mode=none` 或 `condition=on_failure` 的 `agent` 仍为“仅运行，不发送”。现在它接收可信 `ExecutionContext`（此前每次此类运行都会失败，因为 `orchestrator.run` 没有收到 `adapter_context`）。它在对话 `schedule_<task_uuid>` 中获得相同的 `schedule.triggered` 事件，而非用户消息。
- `bot_message` 经过出站策略，并像对话投递一样写入会话记录及监控。

## 聊天提醒

提醒是带 `owner_type='conversation'` 和 `owner_ref='<bot_uuid>:<group|person>_<id>'` 的定时任务，由运行中的 Agent 或 Chat 设置。

- **操作：** `schedule.reminder.create`（仅处理器主体，暴露级别 `none`）、`.list` 和 `.cancel`（处理器以及负责管理的成员）。在 `ReminderService` 中统一实现；`/remind` 调用同一服务。
- **运行访问方式：** Host 将 `reminder_create` / `reminder_list` / `reminder_cancel` 投影为绑定到回复目标的事件工具，因此每个调用工具的 Runner 都无需修改插件即可获得这些工具。`execute_platform_tool` 调用 `ApplicationAPI.execute_for_run`，后者仅接受这三种操作，并构造只允许所调用操作的处理器上下文。这是安装授权的唯一例外：操作仅可作用于运行自身的聊天，而且仅当处理器的 `allow_reminders` 已开启（默认）且适配器支持 `send_message` 时才存在工具。
- **作用域：** 机器人、聊天、请求者与处理器来自冻结的运行会话；参数不能指定聊天。WebUI 调试运行不存在这些工具。
- **处理器：** 冻结为创建者（`agent` 或 `pipeline` 模式）。若其不再存在，提醒遵循机器人的路由。
- **信任：** `instruction_author` 为 `agent`，因此文本保留在事件数据中。成员仅修改时间时保留此字段；`action_spec.reminder` 绝不从输入取得。
- **限制：** 每个聊天 20 条、每个 Workspace 1000 条（不占用已配置定时任务额度）、重复间隔 5 分钟、最远一年后、链深度 3，群组重复提醒需要机器人管理员。免打扰时段（`reminder_quiet_hours` 元数据，`HH:MM-HH:MM` 或 `off`，默认 23:00-07:00）仅适用于固定间隔：具体时刻就是用户要求的时间。

## 阶段性取舍

- Chat 使用每成员上下文（`groupmember_*` 对话作用域）的群聊，各成员历史中看不到主动消息。该消息记录在群组对话中，即共享上下文 Chat 和 Agent 使用的作用域。
- 具有外部对话 ID 的 Chat（Dify 等，`using_conversation.uuid`）在服务商侧保留历史；会话记录写入无法到达该历史。
- 展示各平台的主动消息规则（`platform/proactive.py`：定时任务编辑器、机器人页面、提醒工具结果），但不强制执行：不支持在没有近期用户消息时推送的平台仍在发送时失败，运行记录其原因。
- 主动消息尚无免打扰时段、速率限制或循环保护（调度器自身递归保护除外）。

## 验证

- 单元测试：`tests/unit_tests/schedule/test_conversation_schedule.py`（事件形状、到 Agent/Chat/workflow/discard/filters 的路由、固定 Agent、`[NO_REPLY]`、封禁、阻止、机器人状态、会话记录及监控 ID、旧版动作）和 `plugins/Runner/LocalAgent/tests/test_schedule_event.py`。
- 真实 E2E（LANG-781）：真实 Core、向本地服务回调的 HTTP Bot、仓库内 LocalAgent 软件包，以及记录请求的模拟 OpenAI 模型。Chat 与 Agent 两种路由均通过：回调接收消息，模型在 system 中看到本地时间和指令，无虚构的用户轮次，下一次用户轮次历史包含主动消息，且 `[NO_REPLY]` 不被投递并记录为 `agent_skipped`。

<a id="isolated-sandbox-scope"></a>

## 隔离沙箱作用域

可选布尔值 `graph.share_sandbox` 需要运行时权限才能启用。首先选择加入的工作流拥有延迟创建、每次执行独立的沙箱，并在退出时释放，包括取消时。内联和已保存 Agent、Python 步骤及嵌套工作流均继承一份仅 Host 可用的回执。子级永不释放父级沙箱。代次已变更则操作失败。无作用域的 Python 步骤保留逐步骤的临时会话。

成员可以在隔离 Agent 或消息工作流定时任务上设置 `action_spec.sandbox_group`。只有具有资源管理与运行时权限的原始账号才能编辑、恢复或触发分组任务。派发时重新检查当前成员资格及账号状态。分组身份包含 Workspace 和账号，与插件作用域分开。定时作用域优先于工作流的本地开关，且在运行之间仍可正常进行空闲清理。

无目标 Agent 定时任务使用其稳定的定时对话 ID 作为 Runner 会话 ID。自定义 Runner 模板仍生效。机器人投递保持通常的聊天身份。

插件可为隔离 Agent 或隔离消息工作流请求 `sandbox_scope`。调度器将安装身份与动作分开标记。执行需要当前有效的 `schedule.create` 和 `schedule.sandbox` 授权。Host 将 Workspace UUID、安装 UUID 和标签哈希为独立 Box 命名空间，并通过私有适配器上下文传递。模型输入、对话数据或公开变量均不能设置此身份。工作流 Agent 调用通过其运行时继承。

直接任务分配将请求的内置沙箱工具与 Agent 选择、解析后的目录及 Runner 授权取交集。调度能力不提供直接 Box 命令。Runner 必须遵守要求的复用键，并先获取再绑定。获取回执固定实际的后端特定会话及代次。普通 Runner 列表与绑定排除定时 Box，只有全局范围的部署拒绝隔离获取。作用域不在清理后保留文件。

<a id="delegated-plugin-tools"></a>

## 委托插件工具

仅具有 `sandbox_scope` 且无机器人投递的直接隔离 Agent 动作可请求其他插件的工具。创建安装需要 `schedule.create`、`schedule.sandbox` 以及显式的 `schedule.plugin_tools` 授权。其 `delegated_plugin_tools` 配置列出最多 25 个精确的 `author/plugin:tool` 选项。同一 Workspace 中另一个已启用安装必须在 `spec.permissions.scheduled_tools` 中声明该名称。工作流节点不继承此委托。

提交时，将每个名称纳入 `requested_tools` 并在 `requested_tool_sources` 中固定其所有者。执行时，Core 重新检查创建者、当前选项、目标声明、解析后的目录、显式 Agent `allowed_tools` 以及 Runner `plugin_tools` 授权。排队任务不能变更所有者或替换为同名回调。内置沙箱工具保持独立。

## 定时轮次输入

Core 验证调度器 envelope，并冻结任务及临时引用。文本 Runner 调用一次 `ctx.get_turn_input()`。结构化 Runner 使用 `ctx.get_scheduled_task()` 获取任务，并使用 `GET_PROMPT` 获取有效提示词及引用。使用此 checkout 中的 Core、Plugin Runtime 和 SDK。LocalAgent、Codex、Claude Code 和 ACP 要求 `langbot-plugin>=0.7.37,<0.8`。Runtime 加载它们之前检查此范围。

隔离成员任务使用其已保存指令进行检索。符合资格的插件任务分配使用显式 `action_spec.retrieval_query`，绝不使用从格式化提示词中提取的文本。该字段不赋予任何授权。感知查询的服务商需要同时具备两种上下文授权、匹配的作用域及自己的可调用工具。定时上下文不包含个人聊天身份。
