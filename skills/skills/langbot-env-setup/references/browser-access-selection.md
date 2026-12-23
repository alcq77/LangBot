# 浏览器访问方式选择

选择能够完成任务的最轻量浏览器控制方式。

<a id="decision-order"></a>

## 决策顺序

1. 如果 Codex Computer Use、Claude Computer Use 或其他可见浏览器控制工具可用，使用 `computer-use.md`。
2. 如果没有计算机控制工具，但 Playwright MCP 可用，使用 `playwright-mcp.md`。
3. 如果浏览器会话必须在重启后保留，或需要 OAuth 登录，还应使用 `oauth-browser-profile.md`。
4. 如果在 WSL 环境中运行，补充参考 `wsl-notes.md`。
5. 如果外部网站或模型提供方访问超时，补充参考 `proxy.md`。

<a id="principle"></a>

## 原则

Computer Use 与 Playwright MCP 是两种可选的浏览器控制方式。两种方式都需要能够访问 LangBot 服务，因此服务检查仍应参照 `service-startup.md`。
