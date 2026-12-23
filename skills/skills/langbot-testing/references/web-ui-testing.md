# Web UI 测试

<a id="baseline"></a>

## 基线

- 从 `skills/.env` 读取共享默认设置。
- 打开 `LANGBOT_FRONTEND_URL`。
- 使用 `LANGBOT_BACKEND_URL` 进行后端、API 和日志检查。
- 使用 Playwright MCP 或其他浏览器自动化工具，并复用持久化的已认证浏览器配置文件。

<a id="workflow"></a>

## 工作流程

1. 启动或验证后端。
2. 启动或验证选定的前端。
3. 打开 `LANGBOT_FRONTEND_URL`。
4. 确认侧边栏显示已登录用户而非登录页面。
5. 尽可能通过角色或文本选择器完成目标流程。
6. 检查浏览器控制台错误、可见界面状态和后端日志。

<a id="browser-vs-api-boundary"></a>

## 浏览器与 API 的边界

对于 WebUI 用例，使用浏览器自动化作为验收路径。API 或 curl 检查有助于判断就绪状态、检查已保存配置以及关联日志，但无法覆盖登录状态、表单渲染、前端保存行为、WebSocket 流式输出或控制台回归问题。

对于 UI 用例，curl 可作为报告的支持证据，但不能单独证明用例通过。通过报告应包含可见的浏览器结果，以及能够解释同一次运行的后端/API 诊断信息。

<a id="authentication-notes"></a>

## 认证注意事项

如果用户在一个源（origin）中登录，而 `LANGBOT_FRONTEND_URL` 仍显示 `/login`，只复制所选源必需的认证状态。不要输出令牌值。

<a id="completion-signal"></a>

## 完成标志

报告以下内容：

- 测试的 URL。
- 执行的用户操作。
- 可见结果。
- 后端或网络确认结果。
- 尚存的控制台或后端错误。
