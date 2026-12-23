# 共享运行时源码候选版本（SDK >=0.7.4）

`manifest.yaml` 同时声明 `execution.sharedRuntime: shared-runtime-v1`
**及** `execution.componentModel: stateless-v1`。本源码**未通过认证**，也不声称已通过真实验收；
归档包仍需独立审查、签名方批准及两个工作区的调用验收。

共享运行时，一个进程服务同一制品摘要对应的所有安装，
且 `initialize()` 每个工作进程仅使用空配置运行一次，因此插件把自身对象视为进程范围的单例。

## 每次调用

- 每次命令调用均通过 `get_config()` 读取 `language`、`github_token`、`poll_interval`
  和 `max_events_per_push`；这些值均不保存在插件对象上。
- `initialize()` 直接返回，不启动轮询器，也不读取租户配置或存储。
- 每次 GitHub API 请求均新建本次请求专属的 `httpx.AsyncClient`，
  并使用调用方安装的令牌。

## 按绑定标识保存、撤销时释放

- 每个安装的订阅持久化到 `subscriptions:<instance>:<workspace>:<installation>`，
  因为 Host 存储记录按 `[instance, workspace, owner_type, owner, key]` 作为键，
  并无安装维度。缺少可信绑定的共享工作进程拒绝读取或写入租户状态，而非回退到共享键。
- 每个安装具有一个后台轮询任务，按完整绑定登记。
  它重新进入携带启动时捕获的配置与绑定的调用上下文（分离式后台任务不继承实时调用上下文），
  只轮询该安装的订阅，并使用该安装的凭据推送。
- `on_installation_revoked(binding)` 返回前会取消该安装的轮询器，
  并删除其注册表条目（任务、锁及配置快照）。
- 工作进程升级后仍保留相同安装作用域（只有 `runtime_revision` 变化），
  因此下次调用启动轮询器时会使用新绑定重启任务。

## 已知限制

- 工作进程重启后，事件推送不会自行恢复，直至对应安装再次调用 GitHubKit 命令（查询或 `!gh sub`）；
  共享运行方式不存在安装级的 `initialize()` 钩子。
- 配置变更（例如轮换令牌）会在安装的下一次调用时生效；
  运行中的轮询器此前继续使用已捕获的轮询间隔。
- 升级前写入旧版无作用域 `subscriptions` 记录的订阅不会被共享工作进程接管。
  专属（无绑定）运行继续按原方式使用旧键。
- 测试使用已安装的 SDK、模拟真实记录键的合成 Host KV 存储和桩实现 GitHub 传输。
  这不是 GitHub 或 LangBot 数据库的真实测试，且此处未进行网络出站策略验收。
