# 共享运行时源码候选版本（SDK >=0.7.4）

`manifest.yaml` 同时声明 `execution.sharedRuntime: shared-runtime-v1` **及**
`execution.componentModel: stateless-v1`。本源码**未通过认证**，也不声称通过真实验收；
归档包仍需独立审查、签名方批准以及两个工作区的调用验收。

共享运行时，一个进程服务同一制品摘要的全部安装，`initialize()` 在每个进程中只使用空配置运行一次，
因此插件将自身对象视为进程级单例。

## 每次调用

- 每次调用通过 `get_config()` 读取 `takeover_timeout`、`trigger_words` 和
  `auto_takeover_on_trigger`，均不存储在插件对象上。
- `initialize()` 直接返回，不读取配置，也不执行存储 IO。
- 会话和消息历史在每个安装首次调用时（`load_state()`）延迟加载，因此共享同一对象的 EventListener 与控制台 Page
  始终看到当前调用方安装的会话。
- 一个安装可能服务多个机器人或适配器，因此会话键携带从事件查询解析出的可信机器人身份
  （`<bot_uuid>:<launcher_type>_<launcher_id>`）。没有可信机器人 UUID 的事件不予记录，
  会话拒绝其他机器人或适配器的身份；旧版（无作用域）键将被冻结，而不是并入某个机器人的会话。

## 按绑定标识保存、撤销时释放

- `sessions` / `messages` 缓存存放在以完整绑定为键的安装专属状态中；
  类属性是只读属性，解析为当前调用的状态。
- 持久记录按安装划分命名空间：
  `<instance>:<workspace>:<installation>:ht_storage_schema`、
  `...:ht_session_v2_<sha256(session_key)>`，以及该作用域前缀下旧版 `ht_sessions` / `ht_messages` 备份键。
  Host 存储记录没有安装维度，因此作用域必须体现在插件自己的键中。
  缺少可信绑定的共享工作进程拒绝读写租户状态，而非回退至共享键。
- 会话写锁及不确定写入屏障（`storage_uncertain` / `load_failed`）按安装划分：
  一个安装的写入失败绝不阻塞其他安装。所有修改状态的路径获取安装锁后均重新检查屏障，
  因此已排队等待锁的调用无法跨越其等待期间发生的失败。
  只有显式恢复路径（`reconcile()`，重新读取当前安装的记录）才解除屏障，普通加载永远不会清除它。
- `on_installation_revoked(binding)` 在返回前移除对应安装的缓存会话、历史、锁和屏障。

## 已知限制

- 共享工作进程不接管升级前写入旧版无作用域 `ht_storage_schema` / `ht_session_v2_*` 键的记录；
  专属（无绑定）运行继续使用旧键不变。
- 取消加载后仍可重试；取消写入会持有锁，直至受保护的远程提交结果确定。
  远程结果不确定时会通过屏障隔离该安装，直到执行 `reconcile()`。
- `HumanTakeover` 不保留携带租户数据的分离式后台任务，因此撤销时只需释放缓存。
- 测试使用已安装的 SDK 与模拟真实记录键的合成 Host KV；stdio 回归测试通过操作系统子进程使用真实 SDK。
  并非真实 LangBot 数据库测试。
