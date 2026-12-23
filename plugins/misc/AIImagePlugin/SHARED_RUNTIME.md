# 共享运行时源码候选版本（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 和 `componentModel: stateless-v1`。
已依据多租户约定进行源码审查，但**并未认证**，也不声称已通过真实租户验收。

## 每次调用独立的数据

- 在执行 `!draw` 时，通过 `self.get_plugin_config()` 读取
  `openai_api_key`、`api_base_url`、`model_name` 和 `image_size`。
  租户配置中的任何内容都不会复制到插件对象或 `Draw` 组件上。
- `AIImagePlugin.create_client()` 使用本次调用的 `openai_api_key` 和
  `api_base_url` 新建一个 `AsyncOpenAI` 客户端。该 SDK 客户端只是 httpx 的轻量封装，
  构建成本较低。命令在 `finally` 中关闭客户端，因此连接池不会在调用结束后继续存在。
- 不覆盖 `initialize()`，也不在插件上缓存客户端：共享工作进程仅使用空配置挂载一次插件，
  因此缓存客户端会将某个安装的 API 密钥和基础 URL 带入其他所有安装的 `!draw` 调用。

## 按绑定标识存储的状态

- 无。不存在进程内租户缓存、Host 存储记录或分离式后台任务，因此
  `on_installation_revoked()` 沿用 `BasePlugin` 的空操作。

## 已知限制

- 每次 `!draw` 执行一次异步图片请求；上游服务缓慢或失败只会影响该次命令，客户端仍会关闭。
- API 密钥是由 Host 保存的配置字符串，请限制插件配置的访问权限。
- 本地测试环境未安装 `openai` 包，因此测试将
  `sys.modules["openai"]` 替换为调用记录器，并让两个安装绑定通过同一插件/组件对象运行。
  这些并非真实服务商测试。
- 尚未认证，仍需独立审查、签名方批准，并完成两个工作区的调用验收。
