# LangBot 技能

此目录是 LangBot Agent 技能的**唯一事实来源**：面向 LangBot 生态中的 AI Agent
（Claude Code、Codex、Cursor 及 LangBot 自身 Local Agent）的可复用、按需指令包。

> 这些技能从之前的 `langbot-app/langbot-skills` 仓库（现已归档）汇总到此处。
> 文档和落地页链接到此目录；请勿将技能内容再次复制到别处，应链接此目录。

> **帮助他人搭建聊天机器人？** 不需要本目录中的任何内容。
> 从 <https://langbot.app/llms.txt>, 入手，随后通过
> [`lbctl`](https://github.com/langbot-app/langbot-cli) CLI 或实例 MCP 服务
> （[`langbot-mcp-ops`](skills/langbot-mcp-ops)）管理实例。
> 其余技能均用于开发、测试及部署 LangBot 自身。

## 技能目录

| 技能 | 覆盖内容 |
| --- | --- |
| [`langbot-dev`](skills/langbot-dev) | Core 后端及 Web 前端开发（Quart、Vite、API、迁移、MCP 服务） |
| [`langbot-plugin-dev`](skills/langbot-plugin-dev) | 插件组件、Workspace/平台 API 目录、权限、调试与发布 |
| [`langbot-deploy`](skills/langbot-deploy) | Docker / Compose / Kubernetes 部署、config.yaml、Box Runtime、全局 API 密钥 |
| [`langbot-testing`](skills/langbot-testing) | Agent 及浏览器（WebUI）QA 用例、测试数据和故障排查（`bin/lbs` CLI） |
| [`langbot-env-setup`](skills/langbot-env-setup) | 本地开发/测试环境、浏览器访问、OAuth、代理与启动 |
| [`langbot-mcp-ops`](skills/langbot-mcp-ops) | 通过实例的 MCP 服务（`/mcp`）操作 LangBot |
| [`langbot-space-ops`](skills/langbot-space-ops) | 通过 Space MCP 服务浏览 LangBot Space 市场 |
| [`langbot-eba-adapter-dev`](skills/langbot-eba-adapter-dev) | 为事件驱动 Agent 架构构建平台适配器 |
| [`langbot-skills-maintenance`](skills/langbot-skills-maintenance) | 添加、去重及审计此目录中的技能 |

`skills.index.json` 是机器可读索引（使用 `bin/lbs index` 重新生成）。

## 快速开始（面向 AI Agent）

1. 阅读本 README、`AGENTS.md` 和 `docs/user-guide.md`，了解目录布局。
2. 读取 `skills/.env` 共享本地默认配置。在新计算机中，将 `skills/.env.example` 复制为被 Git 忽略的
   `skills/.env.local`，在此覆盖机器专用配置。绝不提交密钥。
3. 从上方目录中选择范围最小的相关技能，遵循其 `SKILL.md`。

## `lbs` CLI

`lbs` 是 Agent 与浏览器（WebUI）质量保证入口。用于规划和运行浏览器工作流及 Agent 场景，
例如调试聊天，并收集用例专用证据。使用 Python `mock_llm` 和 `log_scan` 工具配置模拟服务商及分析后端日志。

使用[后端回归工具](../tools/README.md) 执行 Core 冒烟测试、后端负载及回归测试、控制平面检查及独立日志扫描。

CLI 要求 Node >= 22.6。`bin/lbs` 包装器是生成的本地入口；
在全新检出目录中，如果缺少它，运行一次 `npm run bootstrap`。
`npm install` 也会通过 `prepare` 脚本重新生成。

```bash
npm run bootstrap    # create bin/lbs if missing
bin/lbs validate     # validate skills/cases/troubleshooting structure
bin/lbs index        # regenerate skills.index.json
bin/lbs env show     # inspect resolved env defaults (redacted)
bin/lbs env doctor   # diagnose local environment readiness
bin/lbs case list --ready
bin/lbs test plan <case-id>
bin/lbs suite plan browser-smoke
bin/lbs suite plan langbot-debug-chat-load-gate
```

## 维护规则

LangBot / LangBot Space **API、Application API 操作或 MCP 工具发生变更**时，
必须在同一变更中更新此目录的对应技能。参见仓库根目录 `AGENTS.md` 中的统一 API 规则。
