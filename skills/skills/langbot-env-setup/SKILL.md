---
name: langbot-env-setup
description: 为 AI Agent 准备本地 LangBot 开发与测试环境。用于配置 WSL 或 Linux 开发环境、共享本地 URL 变量、代理变量、前后端启动、Playwright MCP 浏览器访问、GitHub OAuth 浏览器登录、持久 Chrome 配置文件或后续 Codex 计算机使用环境的路径。
---

# LangBot 环境配置

当任务需要在产品测试或开发验证之前使 LangBot 进入可测试状态时，使用此技能。

## 路由

- **共享本地变量**：使用 URL、路径、浏览器配置文件或代理默认值之前，读取 `../.env`。
- **始终从此处开始**：读取 `references/browser-access-selection.md`，选择浏览器控制方式。
- **LangBot 服务检查与启动**：读取 `references/service-startup.md`。
- **可用计算机使用能力**：读取 `references/computer-use.md`，这种方式通常需要较少的浏览器/MCP 配置。
- **无计算机使用能力但需要浏览器自动化**：读取 `references/playwright-mcp.md`。
- **GitHub OAuth 或持久登录配置文件**：读取 `references/oauth-browser-profile.md`。
- **WSL 专用说明**：仅在 WSL 下运行时读取 `references/wsl-notes.md`。
- **代理配置**：外部登录、模型提供商测试或软件包下载超时时，读取 `references/proxy.md`。
- **仅无头自动化**：仅当配置文件已包含有效的 LangBot 登录状态时使用。不要让 Agent 输入 GitHub 凭据或双重认证信息。

## 规则

- 切勿处理用户的 GitHub 密码、通行密钥、恢复码或双重认证密钥。
- OAuth 登录时，打开可见浏览器，由用户完成凭据输入步骤。
- 复用固定的浏览器配置文件路径，以便 Agent 随后访问已登录的 LangBot 会话。
- 环境专用路径和命令存放在 `references/` 内，而不是本文件中。
- 仅当目标 LangBot 服务均可访问，且浏览器配置文件可以访问 WebUI 时，才视为环境配置完成。
