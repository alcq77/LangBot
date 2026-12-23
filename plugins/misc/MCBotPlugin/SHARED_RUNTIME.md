# 共享运行时部署（`shared-runtime-v1` + `stateless-v1`）

此源码在 `manifest.yaml` 中声明 `execution.sharedRuntime: shared-runtime-v1` 与
`execution.componentModel: stateless-v1`。这只是源码声明：**尚未认证**，无签名归档包，
尚未在真实多工作区部署中验收。具体归档包仍需独立审查与验收运行。

共享运行时，一个 `MCBotPlugin` 对象和一个 `MCBot` 命令组件服务同一制品摘要的所有安装。
安装附加项仅为轻量级上下文，不创建新的对象图。

## 每次调用

- `track_interval` 和 `ping_timeout` 在需要它们的调用内通过 `self.get_config()` 读取
  （`!mcbot status` 的 ping 以及启动安装跟踪器的调用）。共享对象不保存任何配置值。
- 每次调用读取 `get_installation_binding()`，调用结束后绝不保留；
  它是确定应服务哪个安装的绑定、记录和存储记录的唯一授权依据。
  命令、`bind_server`、`unbind_server`、`get_bound_server` 及 `count_playtime` 均在入口解析它。
- `initialize()` 的作用域为进程，仅记录日志：每个工作进程在未知任何安装时以空配置运行一次，
  因此不在此处创建任何与租户有关的状态（也不创建跟踪器）。

## 按绑定标识保存、撤销时释放

- `_states` 以安装作用域 `<instance_uuid>:<workspace_uuid>:<installation_uuid>` 为键，
  保存该安装的 `bindings`、`records` 及待刷盘标志。有意排除 `runtime_revision`，
  避免工作进程升级使租户游戏时长历史失去关联。
- `_track_tasks` 每个安装作用域保存一个游戏时长跟踪器，`_state_locks` 每个作用域保存一个加载锁。
- `BasePlugin.on_installation_revoked(binding)` 取消对应安装的跟踪器（等待上限为 5 秒），
  移除其状态和锁，只操作进程局部状态；撤销期间无可用 Host API。
- 持久状态保存到 `mcbot_bindings:<scope>` 和 `mcbot_records:<scope>`。
  Host 记录键（`[instance_uuid, workspace_uuid, owner_type, owner, key]`）没有安装维度，
  因此安装身份须体现在插件自己的键中；否则同一工作区中两个安装会共享一条记录（第二次绑定会覆盖第一次）。
- 专属（无绑定）工作进程保留旧的 `mcbot_bindings`/`mcbot_records` 键及单个进程内状态，
  即保留原有行为和现有数据。

## 分离式游戏时长跟踪器

跟踪器是分离式任务，因此按安装登记，在撤销时停止。
已有绑定服务器的安装首次调用会启动它，并从该次调用的配置读取采样间隔和 ping 超时；
配置修订会撤销绑定及其任务，后继绑定重新读取配置。

跟踪器在**全新上下文**（`contextvars.Context()`）中运行，而非创建它的上下文。
在调用内创建的任务会继承该调用的授权，该授权在调用返回时被撤销；
随后此任务发起的任何 Host 调用均会失败并返回“Plugin invocation has ended”
（`tests/` 中的 SDK 测试明确断言这一点）。因此跟踪器绝不调用 Host：
它只 ping 服务器，并向其安装的内存记录追加采样数据。
随后在同一安装的某次调用中进行持久化，该次调用拥有对应安装存储记录的授权。

## 已知限制

- 跟踪器收集的采样数据在同一安装下次调用时写入存储。绑定服务器后再也未调用的安装，
  未刷盘采样会随进程丢失（既有语义：插件记录在刷盘前的生命周期始终与进程一致）。
- 跟踪器仅在撤销时停止；与此前一样，在安装没有绑定服务器时仍继续运行（并短路跳过工作）。
- 每个安装的缓存除 14 天记录保留限制外，没有容量上限，只在撤销时释放。
  运行时在卸载、禁用、工作区移除和升级时撤销。
- 不迁移已有的无作用域 `mcbot_bindings`/`mcbot_records` 记录：共享运行时，每个安装均从自己的空状态开始。
  专属工作进程继续按原样读取旧记录。
- 每个安装内撤销操作串行执行，但可能与其他安装调用并发；各安装状态彼此隔离，不共享。
- 仅通过 `mcstatus` ping 服务器；插件不执行其他网络调用。

## 测试

`tests/test_installation_scope.py` 使用已安装 SDK 的 `bind_invocation`，
使两个不同的 `InstallationBinding`（实例及工作区相同，安装 UUID 不同）经同一插件对象运行，
并借助记录键结构与 LangBot 扁平结构相同的桩 Host。
测试验证 B 无法看到 A 的绑定或游戏时长记录、Host 收到两条不同的绑定记录
（修复前为 B 覆盖的一条共享记录）、采样记录只刷盘到所属安装的记录、
跟踪器按绑定登记且撤销时停止并丢弃其记录（其他安装的跟踪器继续运行）、
专属无绑定工作进程保留旧键，以及继承调用上下文的任务被 SDK 拒绝而跟踪器的全新上下文不会被拒绝。
