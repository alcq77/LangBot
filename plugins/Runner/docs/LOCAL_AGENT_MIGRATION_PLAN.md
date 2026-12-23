# 历史本地 Agent 迁移计划

本文档已归档。官方本地 Agent Runner 现已迁移至独立仓库：

```text
/home/glwuy/langbot-app/langbot-local-agent
```

请勿将本文件作为实现指导。目前应以 local-agent 仓库的 README、测试和 LangBot Runner Protocol v1 文档为准。

当前 Protocol v1 规则：

- 使用 `ctx.input` 获取当前事件的输入。
- 不要读取 `ctx.bootstrap`；Protocol v1 不会内联引导信息或历史窗口。需要更多上下文时，使用已授权的历史拉取 API。
- Runner 静态提示词配置可从 `ctx.config["prompt"]` 读取；由 Host 组合生成的实际提示词数据应通过已授权的提示词 API 拉取。
- 不要依赖顶层 `ctx.messages`、`ctx.prompt` 或 `ctx.params`。
- 每次调用 `RunnerResult` 的工厂方法时，都应包含 `ctx.run_id`。
