# Computer Use 浏览器控制方式

当 Codex Computer Use、Claude Computer Use 或其他 Agent 可见的浏览器控制能力可用时，采用此方式。

<a id="why-this-path-is-simpler"></a>

## 此方式为何更简单

Computer Use 可以直接与可见浏览器交互，因此通常无需配置 Playwright MCP 或独立的 MCP 浏览器桥接服务。

<a id="workflow"></a>

## 工作流程

1. 参照 `service-startup.md` 检查 LangBot 后端与前端。
2. 在受控浏览器中打开 WebUI。
3. 如需登录，让用户完成 GitHub OAuth。切勿代为处理凭据或双因素验证。
4. 保留浏览器和配置文件供后续测试使用。
5. 页面显示已登录的 WebUI 后，交由 `langbot-testing` 处理。

<a id="still-required"></a>

## 仍需注意

- GitHub OAuth 或模型提供方测试可能仍需代理。参照 `proxy.md`。
- 如果计算机控制工具中的浏览器重启，持久化配置文件的设置仍可能很重要。如果登录状态必须在重启后保留，参照 `oauth-browser-profile.md`。
