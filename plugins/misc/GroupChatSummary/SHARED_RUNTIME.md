# 共享运行时源码候选版本（SDK >=0.7.4）

`manifest.yaml` 同时声明 `execution.sharedRuntime: shared-runtime-v1` **及**
`execution.componentModel: stateless-v1`。本源码**未通过认证**，也不声称通过真实验收：
归档包仍需独立审查、签名方批准及两个工作区的调用验收。

共享运行时，同一个进程服务同一制品摘要对应的全部安装，
`initialize()` 在每个工作进程中仅以空配置执行一次，因此插件把自身对象视为进程级单例。

## 每次调用

- 每次调用从 `get_config()` 读取 `max_messages`、`default_summary_count`、
  `auto_summary_enabled`、`auto_summary_threshold`、`model` 和 `language`；
  均不存储在插件对象上。
- `initialize()` 直接返回，不读取缓冲区或配置。
- 消息缓冲区和自动总结水位标记在各安装首次调用时（`ensure_loaded()`）延迟加载，
  而非在工作进程启动时加载。

## 按绑定标识保存、撤销时释放

- 缓冲区及水位标记按安装缓存在以完整绑定为键的状态对象中，
  因此共享此对象的监听器、命令和工具组件始终读取调用方安装的群组数据。
- 缓冲区及水位标记按安装持久化到
  `message_buffers:<instance>:<workspace>:<installation>` 和
  `auto_summary_watermark:<instance>:<workspace>:<installation>`，因为 Host 存储记录没有安装维度。
  缺少可信绑定的共享工作进程拒绝读写租户状态，而非回退到共享键。
- 分离式自动总结任务在所属安装作用域下登记，并重新进入使用创建任务时捕获的配置及绑定的调用上下文
  （分离式后台任务不继承实时调用上下文），因此其 LLM 和消息发送调用不会越界访问其他租户。
- `on_installation_revoked(binding)` 在返回前删除对应安装的缓冲区，取消并等待其分离式任务结束。

## 已知限制

- 经组件读取（`summary status`、`summary clear` 及 `summarize_group_chat` 工具）
  时先调用 `ensure_loaded()`；在调用之外直接读取 `plugin.message_buffer`
  只会看到调用方作用域的数据。
- 每个群组的缓冲写入受 `max_messages` 限制；不进行跨安装聚合。
- 升级前写入旧版无作用域的 `message_buffers` / `auto_summary_watermark`
  记录的缓冲区不会被共享工作进程接管。专属（无绑定）运行继续使用原有键。
- 测试使用已安装的 SDK 与模拟真实记录键的合成 Host KV，
  并用桩实现的总结功能验证真实 `_auto_summarize` 绑定上下文重新进入。
  这些并非真实 LLM 或 LangBot 数据库测试。
