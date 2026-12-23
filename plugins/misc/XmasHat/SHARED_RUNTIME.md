# 共享运行时部署（`shared-runtime-v1` + `stateless-v1`）

一个 `XmasHat` 对象和一个 `XmasHatListener` 为具有同一制品摘要的所有安装实例提供服务。

- **配置**：所有值（密钥、模型、提示词、触发词、文本）都在每次调用时通过 `self.plugin.get_config()` 读取。共享对象不保存任何配置数据，且 `initialize()` 不执行租户相关工作。
- **群组开关**：保存在插件存储中（`always_group:<bot_uuid>:<group_id>`）。Host 将插件存储的作用域限制在当前安装实例。
- **进程级保护**：按用户维护的冷却和处理中集合以 `<bot_uuid>:<sender_id>` 为键。机器人 UUID 在 Workspace 中唯一，因此一个安装实例不会限制另一个。生成操作的信号量由整个工作进程共享，仅用于限制并发上游调用数。
- **网络**：每次调用均创建并关闭一个 `httpx.AsyncClient`。
