# 工作区 Runner 插件示例

一个最小化 Runner 插件，演示如何列出并执行已授权的 LangBot Application API 工作区操作。

<a id="features"></a>

## 功能

- **插件清单声明**：在插件级 `spec.permissions.workspace_operations` 中申请 `bot.list` 和 `stats.basic`。插件运行前，成员必须在 WebUI 中确认安装授权。
- **运行时执行**：
  - 调用 `await ctx.api.workspace.list()` 检查已授权的操作及其所属领域。
  - 调用 `await ctx.api.workspace.call("bot.list")` 直接执行已授权的操作。
  - 在完成消息中返回以 JSON 结构组织的结果。
- 用于 LANG-228 的端到端验证。
