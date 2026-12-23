# Playwright MCP 浏览器控制方式

Agent 需要浏览器自动化，但没有可用的 Computer Use 浏览器控制方式时，使用此方式。

<a id="known-paths"></a>

## 已知路径

- 持久化浏览器配置文件：`skills/.env.local` 中的 `LANGBOT_BROWSER_PROFILE`
- Chromium 可执行文件：`skills/.env.local` 中的 `LANGBOT_CHROMIUM_EXECUTABLE`
- Codex MCP 配置：`$CODEX_HOME/config.toml` 或当前 Agent 使用的配置路径。

<a id="mcp-config"></a>

## MCP 配置

固定浏览器配置文件路径，以便 Agent 复用已认证状态。

```toml
[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp@latest", "--no-sandbox", "--executable-path", "<LANGBOT_CHROMIUM_EXECUTABLE>", "--proxy-server", "<LANGBOT_PROXY_SOCKS>", "--proxy-bypass", "localhost,127.0.0.1", "--user-data-dir", "<LANGBOT_BROWSER_PROFILE>"]
```

修改 MCP 配置后，重启 Codex，使 MCP 服务使用新参数重新启动。

<a id="visible-login"></a>

## 可见浏览器登录

对于 OAuth 登录，仅使用 Playwright MCP 的无头浏览器不够。使用相同配置文件启动可见浏览器，让用户完成登录。参照 `oauth-browser-profile.md`。

<a id="common-failures"></a>

## 常见故障

- 修改配置后 MCP 仍使用旧参数：重启 Codex，或终止旧的 `playwright-mcp` 进程并重新启动会话。
- OAuth 登录期间浏览器为无头模式：使用 `oauth-browser-profile.md` 中的可见浏览器登录命令。
