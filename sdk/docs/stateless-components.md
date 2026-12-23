# 无状态组件模型（`stateless-v1`）

已认证跨租户插件在每个制品摘要对应的 worker 中使用一个 `BasePlugin` 对象，并为每个声明的组件 manifest 使用一个对象。
因此，同类型的多个已声明组件拥有各自的共享对象。
安装附着为轻量级不可变上下文，不会创建另一套插件/组件对象图。

## Manifest 声明

```yaml
execution:
  python:
    path: main.py
    attr: Plugin
  sharedRuntime: shared-runtime-v1
  componentModel: stateless-v1
```

只有 `sharedRuntime` 而没有 `componentModel: stateless-v1`，不具备认证资格。旧版源码及未签名软件包仍兼容专用路径。
OSS 不内置签发者公钥，只支持专用执行；不支持在 OSS 中配置认证密钥。Cloud 拒绝不受信任或旧版已签名证书，而不是将其视为未签名。

## 编程契约

- 将 `BasePlugin` 及每个组件对象视为进程级单例。
- 保持 `initialize()` 处于进程范围。每个 worker 运行一次，而不是每个安装执行一次。
- 在 `BasePlugin` 上使用 `self.get_config()` 读取安装配置。在组件中使用 `self.get_plugin_config()` 或 `self.plugin.get_config()`。
- 不要将配置、凭据、Workspace ID、请求数据或安装标识复制到实例字段或模块全局变量。
- 不修改返回的配置。Runtime 为每次调用安装不可变快照；`get_config()` 返回兼容性副本。
- 使用 SDK Host API 执行租户存储、凭据、文件、日志、模型、工具及 RAG 操作。授权来源于任务局部的 `InstallationBinding`。
- 若需要标识，在调用期间使用 `get_installation_binding()`。调用返回后不要保存它。
- 组件必须可重入：不同 Workspace 的调用可能在同一对象上重叠。
- SDK 不追踪你创建的任务的所有权。若分离携带租户数据的工作，须自行维护以完整安装绑定为键的注册表，并在 `on_installation_revoked` 中停止它再返回。
- 进程级缓存仅可包含公开或制品级数据。保存租户状态的缓存必须包含完整安装绑定，并在 `BasePlugin.on_installation_revoked()` 中释放。

此契约有意匹配未来无服务器执行模型：组件方法依赖输入及调用上下文，而租户状态保留在 Host 服务中。目前版本仍使用长生命周期 worker；不提供无服务器部署模式。

## 安装撤销

一套对象图服务同一制品摘要的所有安装，不会按安装销毁，因此释放绑定键控的进程状态是插件自身责任：

```python
class MyPlugin(BasePlugin):
    def __init__(self) -> None:
        super().__init__()
        self._caches: dict[str, Cache] = {}

    async def on_installation_revoked(self, binding: InstallationBinding) -> None:
        self._caches.pop(binding.installation_uuid, None)
```

运行时在取消该安装的在途消息并分离其槽位后，对每个安装调用此方法一次。
卸载、禁用、移除 Workspace 和升级（新修订版激活时撤销被取代绑定）均触发它。
专用 worker 采用关闭而非分离方式，因此此钩子只在共享部署中运行；专用状态随进程消失。

调用期间没有活跃调用上下文，因此 Host API（存储、配置、绑定查询）不可用，只有 `binding` 参数标识安装。
返回 `None`；异常被记录且绝不阻塞撤销。每个安装的调用串行执行，但可能与同一对象图上的其他安装调用重叠。

## 示例

```python
class LookupTool(Tool):
    async def initialize(self) -> None:
        # Process-wide initialization only.
        self.http = StatelessHTTPTransport()

    async def call(self, params, **kwargs):
        config = self.get_plugin_config()
        # Fetch secrets through Host APIs in the current invocation.
        return await self.http.lookup(config["endpoint"], params)
```

不要这样写：

```python
async def initialize(self):
    self.endpoint = self.plugin.config["endpoint"]
    self.api_key = self.plugin.config["api_key"]
```

共享初始化没有租户配置，因此上述代码会捕获空或过期数据，或直接失败。任何尝试将调用配置保留在共享对象上的做法都将阻塞认证。

## 兼容性

旧版源码和未签名软件包保留专用 worker 及现有对象/配置语义。
OSS 仅支持专用模式，不支持配置认证密钥。Cloud 必须拒绝无效或旧版已签名归档，而不是将其视为未签名。
无状态规则是可选加入的认证契约。仅添加 manifest 字段并不足够：源码审核及并发测试必须证明实现遵循该契约。
