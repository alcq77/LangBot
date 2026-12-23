# LangBot QA 技能用户指南

阅读 `README.md` 与 `AGENTS.md` 后，将本指南作为首选操作流程。

## 1. 配置本地输入

阅读 `skills/.env`，然后创建 `skills/.env.local` 存放本机值。
不要提交 `.env.local`、浏览器配置文件、报告、令牌、API 密钥、OAuth 状态或服务商凭据。

真实浏览器 QA 的最少本地字段：

```bash
LANGBOT_REPO=/path/to/LangBot
LANGBOT_WEB_REPO=/path/to/LangBot/web
LANGBOT_BACKEND_URL=http://127.0.0.1:5300
LANGBOT_FRONTEND_URL=http://127.0.0.1:3000
LANGBOT_DEV_FRONTEND_URL=http://127.0.0.1:3000
LANGBOT_BROWSER_PROFILE=/path/to/langbot-browser-profile
LANGBOT_CHROMIUM_EXECUTABLE=/path/to/chromium-or-playwright-chrome
LANGBOT_E2E_LOGIN_USER=qa-local@example.com
```

`LANGBOT_E2E_LOGIN_USER` 为本地 QA 账户。
设置自动化使用当前检出版本的 LangBot 恢复密钥初始化或刷新该本地账户，并写入浏览器 `localStorage` 令牌。
不需要用户的 GitHub 或 Space 凭据。

## 2. 检查就绪情况

从 `skills/` 执行：

```bash
bin/lbs env show
bin/lbs env doctor
bin/lbs validate
bin/lbs index --check
```

运行真实浏览器用例前，`env doctor` 应报告后端及前端 URL 可达。
缺少 Space 服务商凭据不等于 LangBot 产品通过；分类为 `env_issue`，并在测量调试聊天性能前配置本地 Space 服务商。

## 3. 启动服务

从 `LANGBOT_REPO` 启动后端：

```bash
cd "$LANGBOT_REPO"
uv run main.py
```

从 `LANGBOT_WEB_REPO` 启动独立前端并使其指向后端：

```bash
cd "$LANGBOT_WEB_REPO"
VITE_API_BASE_URL="$LANGBOT_BACKEND_URL" pnpm dev --host 0.0.0.0
```

若缺少 `VITE_API_BASE_URL`，浏览器测试虽可加载 Vite 页面，却将 API 请求发往前端端口，导致虚假 UI 失败。

## 4. 准备用户路径测试数据

对于 Local Agent 调试聊天用例及用户路径性能门禁：

```bash
node scripts/e2e/ensure-local-agent-pipeline.mjs --write-env
```

脚本执行：

- 刷新本地 QA 登录与浏览器令牌；
- 将本地向导标记为已跳过；
- 创建或更新本地 QA 流水线；
- 扫描 Space LLM 模型、测试候选模型，并切换到第一个可用 Space 模型，配置已测试的备用模型；
- 将 `LANGBOT_PIPELINE_URL`、`LANGBOT_PIPELINE_NAME` 及 Local Agent 流水线/模型变量写到 `skills/.env.local`；
- 无可扫描或测试的 Space 模型时返回 `env_issue`。

有用的模型控制：

```bash
LANGBOT_E2E_MODEL_TEST_LIMIT=8
LANGBOT_E2E_MODEL_FALLBACK_COUNT=3
LANGBOT_E2E_SKIP_MODEL_UUIDS=uuid-a,uuid-b
LANGBOT_E2E_SKIP_MODEL_NAMES=model-a,model-b
LANGBOT_E2E_SCAN_SPACE_MODELS=true
```

设置过程向流水线配置写入当前运行时兼容的 `max-round` 值，因为此后端在消息截断期间仍直接读取该字段。不要将其视为长期 QA 契约。

## 5. 运行门禁

跨仓库契约门禁（无模型调用）：

```bash
bin/lbs suite plan langbot-workspace-contract-gate
bin/lbs suite run langbot-workspace-contract-gate --run-id langbot-workspace-contract-local
```

自顶向下的 Workspace 发布门禁（浏览器工作流程及一项复杂 Agent 任务）：

```bash
bin/lbs suite plan langbot-workspace-release-gate
bin/lbs suite run langbot-workspace-release-gate --run-id langbot-workspace-release-local --include-manual-check
```

复杂 Agent 用例之后立即运行 `agent-run-ledger-audit`。
测试实例有并发操作员流量时，设置 `LANGBOT_AGENT_RUN_ID`。

快速契约门禁，无须真实服务：

```bash
bin/lbs suite run langbot-performance-contract-gate --run-id langbot-contract-local
```

对于真实 Core 冒烟、控制平面延迟及独立后端日志检查，使用[后端回归工具](../../tools/README.md)。

浏览器可见用户路径性能门禁：

```bash
bin/lbs suite plan langbot-user-path-performance-gate
bin/lbs suite run langbot-user-path-performance-gate --run-id langbot-user-path-local --include-manual-check
```

受控调试聊天消息路径负载门禁（人工/非必需；共享 `LANGBOT_FAKE_PROVIDER_URL` 时串行执行模拟服务商用例）：

```bash
bin/lbs suite plan langbot-debug-chat-load-gate
bin/lbs test run langbot-fake-provider-debug-chat-load --run-id langbot-fake-load-local
bin/lbs test run langbot-fake-provider-debug-chat-slow-load --run-id langbot-fake-slow-local
bin/lbs test run langbot-fake-provider-debug-chat-fault-recovery --run-id langbot-fake-fault-local
bin/lbs test run langbot-space-debug-chat-concurrency-smoke --run-id langbot-space-smoke-local
```

跨流水线调试聊天隔离为独立人工回归门禁，因为当前发行版可能因产品缺陷 #2286 而失败：

```bash
bin/lbs suite plan langbot-debug-chat-isolation-gate
bin/lbs suite run langbot-debug-chat-isolation-gate --run-id langbot-debug-chat-isolation-local --include-manual-check
```

先运行 `langbot-fake-provider-debug-chat-load`。
它启动本地 OpenAI 兼容模拟服务商，创建匹配的服务商/模型/流水线，然后通过真实后端发送并发 WebSocket 调试聊天消息。
使用 `langbot-fake-provider-debug-chat-slow-load` 衡量同一路径在确定性流式延迟下的表现。
使用 `langbot-fake-provider-debug-chat-fault-recovery` 注入有界服务商 HTTP 故障，并确认后续调试聊天请求能够恢复。
使用单独的 `langbot-debug-chat-isolation-gate` 验证两条流水线上的并发调试聊天流量不会跨流水线边界泄露助手回复；当前发行版可能因 #2286 未通过此门禁，因此产品修复合入前将其排除于正常负载门禁。
`langbot-space-debug-chat-concurrency-smoke` 只用作低流量真实服务商冒烟；它包含 Space/模型/网络延迟，归因于 LangBot 前应与模拟服务商基线比较。

`manual_check` 表示 Agent 必须确认该运行窗口声明的先决条件。
声明设置自动化时，运行输出可能以 `env_issue` 提前停止；将产品路径视为已测量前先修复环境输入。

## 6. 阅读结果

测试集报告位于 `skills/reports/`。证据位于 `skills/reports/evidence/<run-id>/`。

对于性能用例，检查：

- `metrics.json` 中的 p50/p95/p99、错误率及总耗时；
- `automation-result.json` 中的阈值判断及制品；
- `console.log` 与 `network.log` 中的前端/API 失败；
- 后端日志中的服务商、Runner、WebSocket 或持久化故障。

尚未将服务商/工具/网络时间分离或排除时，不要将用户路径性能结果判定为 LangBot 开销回归。
