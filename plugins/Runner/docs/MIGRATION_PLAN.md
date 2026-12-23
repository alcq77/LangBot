# 历史迁移计划

本文档已归档。官方 Runner 插件直接针对 Runner Protocol v1 开发；对于此前未发布的设计，不支持中间协议或兼容层。

当前实现指导见：

- [README.md](../README.md)
- 每个插件自己的 `README.md`
- LangBot Host 在 `docs/agent-runner-pluginization/` 下的文档

本仓库当前的 Protocol v1 规则：

- 不得依赖顶层 `ctx.params`、`ctx.prompt` 或 `ctx.messages`。
- Host 提供 Pipeline 适配器元数据时，从 `ctx.adapter.extra["params"]` 读取适配器参数。
- 不要读取 `ctx.bootstrap`；Protocol v1 不会内联引导信息或历史窗口。需要更多上下文时，使用已授权的历史拉取 API。
- 使用 `ctx.input` 获取当前事件输入。
- 每次调用 `RunnerResult` 工厂方法时，都应包含 `ctx.run_id`。
- 在 `RunnerResult.state_updated(...)` 中使用显式的状态作用域。
