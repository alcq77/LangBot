# 共享运行时源码候选版本（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 和 `componentModel: stateless-v1`。
已依据多租户约定进行源码审查，但**并未认证**，也不声称已通过真实租户验收。

- 每次调用使用 `self.get_config()` / `self.get_plugin_config()` 读取配置。
  HelloPlugin 未声明配置项（`spec.config: []`），因此共享工作进程不会读取租户设置；
  安装的任何数据都不会复制到插件、组件或模块全局变量。
- `initialize()` 为空，因此共享工作进程不会使用其他安装的设置初始化。

## 每次调用

- `GetWeatherAlerts.call` 根据参数构建 NWS URL，并为每次请求新建
  `httpx.AsyncClient`（`components/tools/get_weather_alerts.py`）；
  不在共享工具对象上缓存客户端、响应或参数。
- `DefaultEventListener` 的处理器只设置收到的事件上的 `event_context.event.user_message_alter`；
  不跨事件保存状态。
- `Info` 根据当前命令调用的 `ExecuteContext` 构建回复。
- 不修改 SDK 进程全局设置。

## 身份

不派生上游或租户身份：插件不暴露用户专属服务商状态，也不调用依赖身份作用域的 Host API。

## 测试

`tests/test_shared_runtime.py` 使用真实 SDK 的 `bind_invocation(...)` 和
`InstallationBinding`，让同一插件/组件对象图跨两个不同的 `InstallationBinding` 值运行，
并断言：（a）共享工具解析本次调用的配置，生成与安装无关的结果且不保留属性；
（b）监听器仅修改该事件上下文。HTTP 回复采用模拟方式，未使用真实网络或服务商账户。

## 已知限制

- `spec.config` 为空：无安装设置需要解析，共享和专属路径行为一致。
- 不声称已认证，仍需独立审查及两个工作区的调用验收。
