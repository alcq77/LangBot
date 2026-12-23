# 共享运行时部署（`shared-runtime-v1` + `stateless-v1`）

本源码在 `manifest.yaml` 中声明 `execution.sharedRuntime: shared-runtime-v1` 与
`execution.componentModel: stateless-v1`。这仅是源码声明：**未认证**、没有已签名归档，且尚未在真实多 Workspace 部署中验收。
确切归档仍需独立审核及验收运行。

共享部署下，一个 `ScheNotify` 对象及每个声明组件各一个对象服务同一制品摘要的所有安装。安装附着是轻量级上下文，不会创建另一套对象图。

## 每次调用

- `language` 及 `timezone` 配置在使用它们的命令与 Tool 组件内，通过 `self.plugin.get_config()` 读取。
  共享对象或调度事件中不存储配置值：提醒存储含时区的时刻，使分离调度器能够与当前 UTC 时间比较，不读取任何安装配置。
- 每次调用读取 `get_installation_binding()`，绝不在调用结束后保留；其决定 `add_scheduled_event`、`get_scheduled_events` 与 `delete_scheduled_event` 读写哪个安装的日程。
- 同一安装内，提醒归属从可信平台会话推导的完整会话标识
  `(bot_uuid, target_type, target_id)`。
  `!sche` 与 `!dsche` 命令传递此键，`delete_scheduled_event` 拒绝移除不属于调用方会话的记录，因此同一安装的两个机器人、或具有相同 ID 的私聊/群聊命名空间，绝不会被视为同一会话。
- `initialize()` 处于进程范围，仅记录日志：在任何安装可知前使用空配置，每 worker 运行一次，因此不会启动调度器。

## 每个绑定，撤销时释放

- `_events` 以安装范围 `<instance_uuid>:<workspace_uuid>:<installation_uuid>` 为键，仅保存该安装的待处理提醒。`runtime_revision` 刻意排除于令牌之外，避免 worker 升级使租户待处理提醒在进程生命周期内成为孤立数据。
- `_loops` 为每安装范围保存一个分钟级调度器任务。
- `BasePlugin.on_installation_revoked(binding)` 取消该安装调度器（有界等待 5 秒）并丢弃其待处理提醒，因此已撤销安装绝不会在此后触发已设定通知。
- 日程仅存于内存（既有行为不变）：提醒的任何相关信息均不写到 Host 存储，所以撤销没有待清理持久行。
- 专用（无绑定）worker 保留单个无绑定日程及原有行为，其调度器由进程关闭停止。

## 分离调度器

每个安装的调度器为分离任务，按安装注册并由撤销停止。
任务从空 `contextvars.Context()` 开始，而非调度调用上下文的副本；副本会携带 SDK 的每操作审计关联，SDK 在操作返回时关闭它，导致每次后续发送均以 `Plugin audit invocation has ended` 失败。
任务以显式参数携带安装范围并重新进入启动它的调用：调度时间捕获的处理器、配置及绑定重新传入 `bind_invocation(...)`，在循环整个生命周期内生效，因此提醒触发时的每个 `SEND_MESSAGE` 均可归因到调度它的安装，而非回退至 worker 连接默认值。
`on_installation_revoked(binding)` 取消任务，任务退出该范围并随之丢弃权限；相同钩子丢弃安装待处理提醒，所以撤销（或升级后）的安装之后既不能触发也不能发送。
由于范围令牌排除 `runtime_revision`，worker 升级为相同令牌提供新绑定；下一次调度调用取消被取代的任务，并在新绑定下重启循环，同时保留安装待处理提醒。
调度器自身绝不读取配置或其他调用范围 API：交付与语言无关（`NOTIFY_PREFIX`）。

## 已知限制

- 调度器在内存中运行：进程重启时丢失待处理提醒（与原有行为一致）。
- 编辑 `language` 配置只影响后续调用产生的消息；通知交付本身不读取配置，因为前缀与语言无关（此前每语言查询为两种支持语言生成相同字面量，已被移除）。
- `get_scheduled_events()` 返回待处理事件记录的新列表；记录本身为活跃字典，调用方不得修改。
- 一个安装的队列最多保存 `MAX_EVENTS_PER_INSTALLATION`（100）个提醒，每条存储消息上限为 `MAX_MESSAGE_LENGTH`（2000）字符；更多提醒会收到拒绝消息，而不是持续增大 worker 内存。Host 拒绝的交付保持排队并记录失败次数，下一轮重试而非丢弃。
- 每安装状态仅通过撤销释放。运行时在卸载、禁用、Workspace 移除及升级时撤销。
- 每安装的撤销串行进行，但可能与其他安装的调用重叠；每安装状态隔离，不共享任何数据。

## 测试

`tests/test_installation_schedule.py` 使用已安装 SDK 的 `bind_invocation`，通过一个记录通知中继的 Host 桩，在同一插件对象中驱动两个不同的
`InstallationBinding`（实例与 Workspace 相同，安装 UUID 不同）。
断言 B 的 `get_scheduled_events` 仅返回 B 的提醒（修复前从一个共享列表返回两者），A 的调度器仅触发 A 的到期提醒且保留 B 的待处理提醒，调度器按绑定注册并由撤销停止，丢弃被撤销安装的日程（无迟到交付）而另一安装日程保留，`initialize()` 不启动调度器，且范围令牌为完整绑定。

第二轮测试新增：分离中继的 Host 调用携带调度安装的绑定（修复前为 `None`）；worker 升级在新绑定下重启循环，而非通过已取代任务交付；`!sche`/`!dsche` 及 Tool 使用完整会话标识，因此相同 ID 的其他机器人或命名空间不会被列出或删除（修复前命令列出并删除另一会话提醒）；发送被拒绝时仍排队并记录失败次数；等待发送期间另一个调用删除记录时，不再因 `list.remove` 抛出 `ValueError`；队列有界且提醒文本不再写入调试日志。
