# OAuth 浏览器配置文件

当 LangBot 或 LangBot Space 需要 GitHub OAuth 登录，且 Agent 后续需要复用已认证的浏览器状态时，请参考本文档。

首先读取 `skills/.env` 中的 `LANGBOT_BACKEND_URL`、`LANGBOT_FRONTEND_URL`、`LANGBOT_BROWSER_PROFILE`、`LANGBOT_CHROMIUM_EXECUTABLE` 及默认代理设置。

## 规则

- 切勿处理用户的 GitHub 密码、通行密钥、恢复码或双重认证密钥。
- 打开可见浏览器，由用户完成凭据输入步骤。
- 复用固定的浏览器配置文件路径。
- 不输出令牌值；可以报告 localStorage 的键名。

## 手动可见登录流程

1. 根据 `service-startup.md` 验证 LangBot 后端可以访问。
2. 使用持久化配置文件启动可见的 Chromium 窗口：

```bash
setsid "$LANGBOT_CHROMIUM_EXECUTABLE" \
  --no-sandbox \
  --ozone-platform=x11 \
  --user-data-dir="$LANGBOT_BROWSER_PROFILE" \
  --proxy-server="$LANGBOT_PROXY_SOCKS" \
  --proxy-bypass-list="$LANGBOT_NO_PROXY" \
  "$LANGBOT_BACKEND_URL/login" \
  >/tmp/langbot-visible-chrome.log 2>&1 < /dev/null &
```

3. 由用户完成：

```text
Login with Space -> Login with GitHub -> GitHub credentials / 2FA -> authorize
```

4. 接下来 Agent 可以复用同一配置文件进行自动化检查。

## 预期成功状态

登录后，LangBot 应从 `/login` 重定向至所选来源的其他地址，例如 `/home/...`。

预期可见信号：

```text
LangBot
Dashboard
Home
Bots
Pipelines
Knowledge
Extensions
```

预期 localStorage 键名：

```text
token
userEmail
langbot_language
```

如果用户在一个来源完成登录，但 `LANGBOT_FRONTEND_URL` 仍然显示 `/login`，只在来源之间复制必要的认证状态。不要输出令牌值。
