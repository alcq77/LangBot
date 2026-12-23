# 共享运行时源码候选版本（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 和 `componentModel: stateless-v1`。
已依据多租户约定进行源码审查，但**并未认证**，也不声称已通过真实租户验收。

## 每次调用独立的数据

- 每个 `spec.config` 值（`server_url`、`api_token`、`timeout_seconds`、
  `allow_insecure_http`、`scope_mode`、`scope_id`、`allow_default_scope`、`auto_recall`、
  `capture_user_messages`、`capture_project_writes`、`max_context_bytes`、`search_limit`）
  都由 `PowerContextPlugin.settings()` 在调用内从 `self.get_config()` 解析。
  不将配置值复制到插件对象或任何组件对象。
- Bearer 令牌只从同一个单次调用配置解析，不从其他来源获取。不读取进程环境变量：
  若进程全局凭据与安装自行选择的 `server_url` 组合使用，某个安装就可能向其控制的主机发送工作进程凭据。
  安装 A 的令牌绝不会发给安装 B 的端点。
- `PowerContextSettings.new_client()` 为即将发送请求的调用构建传输客户端。
  `PowerContextClient` 不保存连接：每次请求打开自己的 `httpx.AsyncClient`，因此客户端是仅携带此次调用端点
  和 Bearer 令牌的轻量描述对象。`PromptPreProcessing` 桥接组件每轮解析一次设置，
  并在该轮的解析、准备、捕获步骤中复用客户端。
- 不覆盖 `initialize()`：共享工作进程只使用空配置挂载一次，
  因此不存在可能捕获租户配置的进程范围位置。

## 按绑定标识保存的状态

- 无。插件不保留进程内租户状态、Host 存储记录或分离式后台任务，因此无需按安装绑定标识保存数据，
  也没有需要 `on_installation_revoked()` 释放的内容；`BasePlugin` 默认空操作是正确的。
- Server 以聊天身份摘要为键保存聊天绑定。委托调用使用单独的绑定，以 Host 的 `project_scope_id` 为键；
  该标识包含工作区、调度安装，以及任务或项目作用域。缺少项目作用域时，不得选择聊天绑定或 Server 默认绑定。
  工作进程不缓存绑定或已解析的作用域。

## 已知限制

- 不同安装的并发调用共享插件和组件对象。桥接组件可重入：不跨 `await` 保留可变状态，
  每轮状态为任务局部状态。
- 历史上下文作为具有明确边界的不可信数据注入；插件不会依据它授权或执行操作。
- `api_token` 是限定于单个安装的 Host 存储配置字符串，绝非进程环境变量。
  请限制插件配置的访问权限，并为远程 Server 使用 HTTPS。
- 除非显式开启 `allow_insecure_http`，否则继续拒绝远程明文 HTTP；这是部署选择，并非网络沙箱。
- 测试使用记录 HTTP 传输和模拟 PowerContext 回复，让真实插件及组件对象跨两个 `InstallationBinding` 值运行。
  并非付费或真实 PowerContext Server 测试。
- 尚未认证，仍需独立审查、签名方批准及两个工作区的调用验收。
