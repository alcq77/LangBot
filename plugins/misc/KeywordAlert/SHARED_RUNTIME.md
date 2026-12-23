# 共享运行时部署（`shared-runtime-v1` + `stateless-v1`）

此源码在 `manifest.yaml` 声明 `execution.sharedRuntime: shared-runtime-v1` 和
`execution.componentModel: stateless-v1`。这仅是源码声明：**尚未认证**，没有签名归档包，
也尚未在真实多工作区部署中验收。具体归档包仍需独立审查和验收运行。

共享部署时，一个 `KeywordAlert` 对象和一个 `KeywordMonitor` 事件监听器服务该制品摘要的全部安装。
安装附加项是轻量级上下文，不会另外创建对象图。

## 每次调用

- 每条群消息调用中，从插件通过 `self.get_config()`，或从监听器组件通过 `get_plugin_config()`，
  读取 `keywords`、`group_ids`、`admin_id`、`bot`、`case_sensitive` 及 `cooldown_seconds`。
  不在共享对象存储任何配置值。
- 每次调用读取 `get_installation_binding()`，不会在调用结束后保留；
  当解析当前安装的冷却时间表时读取该绑定。
- `initialize()` 是进程范围的，仅记录日志：每个工作进程使用空配置运行一次，
  此时还未知任何安装。

## 按绑定标识保存、撤销时释放

- `_cooldowns` 首先以安装作用域 `<instance_uuid>:<workspace_uuid>:<installation_uuid>` 为键，
  再以 `(group_id, keyword)` 为键。有意从标记中排除 `runtime_revision`，
  防止工作进程升级为租户开启新的冷却窗口。
- `BasePlugin.on_installation_revoked(binding)` 仅移除对应作用域，并只操作进程局部状态；
  撤销期间没有可用的 Host API。无持久化数据，因此不涉及持久记录。
- 专属（无绑定）工作进程维持单个无绑定的冷却时间表，即原有行为。

## 已知限制

- 冷却时间仅保留在内存中，生命周期与进程一致（此前已有的行为，未改变）：
  工作进程重启将清除冷却时间；撤销将清除该安装的窗口。
- 各安装的冷却时间表随所见不同（群组、关键词）对的数量增长，撤销时释放。
  运行时在卸载、禁用、工作区移除和升级时执行撤销。
- 每个安装内部的撤销操作是串行的，但可能与其他安装的调用并行；
  每个安装的状态彼此隔离，不共享数据。
- 告警发送在群消息调用内部运行，因此使用当前调用的授权；插件不创建分离式后台任务。

## 测试

`tests/test_installation_cooldown.py` 利用已安装 SDK 的 `bind_invocation`，
让一个插件对象与一个真实 `KeywordMonitor` 组件对象跨两个不同的 `InstallationBinding` 运行
（实例及工作区一致，安装 UUID 不同），并使用记录告警转发的桩 Host。
测试断言同群内相同消息会为**每个**安装生成一条告警（修复前总共只有一次转发，
因为 A 的进程全局 `(group, keyword)` 冷却机制抑制了 B）；
同一安装内的重复消息仍会被冷却机制抑制；
撤销只释放被撤销安装的时间表（其下一次告警可再次触发，其他安装不受影响），
并且作用域标记为完整绑定。
