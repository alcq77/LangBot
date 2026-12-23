---
name: langbot-dev
description: 开发、测试及调试 LangBot Core 和 WebUI。用于基于变更选择测试、pytest 夹具和单用例回归诊断。在 LangBot 仓库内工作时使用，涵盖后端（Python/Quart，src/langbot/pkg）、Vite/React Web UI、HTTP API 控制器/服务、Alembic 迁移及 MCP 服务器。包含开发环境（uv、pnpm）、仓库布局、API 认证模型（用户令牌 / API 密钥 / 全局密钥）、添加 API 端点，以及 API 变更必须更新 MCP 服务器及 Skills 的规则。触发短语为 "langbot backend"、"langbot dev"、"langbot api"、"add langbot endpoint"、"langbot migration"。
---

# LangBot Core 开发

此 Skill 涵盖 LangBot Core（主仓库）的开发，与插件开发（参见 `langbot-plugin-dev`）
和部署（`langbot-deploy`）不同。

## 技术栈

- **后端**：Python `>=3.11,<4.0`，通过 `uv` 管理依赖。框架：**Quart**（异步 Flask）。
  在 `http://127.0.0.1:5300` 提供 HTTP API 和预构建 Web UI。
- **前端**（`web/`）：**Vite + React Router 7 + shadcn/ui + Tailwind**，
  由 `pnpm` 管理。开发服务器位于 `:3000`。（不是 Next.js，`dev` 脚本为 `vite`。）

## 开发环境

```bash
# Backend
pip install uv
uv sync --dev
uv run main.py            # API + UI on http://127.0.0.1:5300

# Frontend (separate terminal)
cd web
cp .env.example .env
pnpm install
pnpm dev                  # http://127.0.0.1:3000 (reads VITE_API_BASE_URL)

# Lint/format hooks (CI runs the same checks)
uv run pre-commit install
```

首次运行生成 `data/config.yaml`；数据库默认使用 SQLite（支持 PostgreSQL）。
启动时自动运行迁移。

## 仓库布局（关键路径）

```
src/langbot/
├── __main__.py             # entrypoint, CLI flags (--standalone-runtime/-box/--debug)
├── pkg/
│   ├── api/
│   │   ├── application/    # Unified API: Workspace operation catalog + ExecutionAPI
│   │   ├── http/           # Quart controllers + services
│   │   │   ├── controller/groups/   # route groups (@group.group_class)
│   │   │   └── service/             # business logic (called by controllers AND MCP)
│   │   └── mcp/            # MCP server (declarative.py = operation→tool table, server.py, mount.py)
│   ├── core/               # app bootstrap, stages, task manager
│   ├── workflow/           # workflow processor engine: graph.py (step catalog, validation), flow.py
│   │                       #   (walker: branches, loop, delay budget), steps.py, guide.py (assistant guide)
│   ├── schedule/           # scheduled tasks (engine, actions incl. workflow runs)
│   ├── platform/ provider/ pipeline/ plugin/ box/ skill/ rag/ vector/
│   ├── command/ persistence/ storage/ config/ entity/ telemetry/
│   └── templates/config.yaml        # config template (top-level: api, system, plugin, box, space...)
web/                        # Vite SPA
docs/                       # public docs site (zh/en/ja), published to langbot.app/docs
dev-docs/                   # internal design notes, contracts, reviews (not published)
plugins/                    # official plugins, released independently of Core
skills/                     # agent skills + lbs QA harness
tests/  tools/  scripts/    # Core tests, regression harness, maintenance scripts
docker/                     # compose / k8s deployment
```

参见根目录 `AGENTS.md` 中的“Repository Layout”，了解 `docs/` 与 `dev-docs/` 的规则。

## HTTP API 认证模型

通过 `pkg/api/http/controller/group.py` 中的 `AuthType` 按路由声明认证：

- `NONE` — 公开。
- `USER_TOKEN` — Web UI JWT（`Authorization: Bearer <jwt>`）。
- `API_KEY` — `X-API-Key` 或 `Authorization: Bearer <key>`。
- `USER_TOKEN_OR_API_KEY` — 二者任选。

经过认证的路由取得不可变的 `RequestContext`，包含主体、授权的 Workspace 成员身份、
固定角色权限、实例、请求 ID 和部署位置代次。浏览器的 `X-Workspace-Id` 仅是选择器，
始终与 Account 成员身份核对。租户服务必须接收此上下文（或显式可信执行上下文），
缺少时必须拒绝访问。

API 密钥认证接受：

1. `config.yaml` 中 `api.global_api_key` 的**全局密钥**，仅限恰有一个本地 Workspace 的社区实例；
   然后
2. **Web UI 密钥**，一次性 `lbk_` 秘密只以哈希保存，绑定至一个 Workspace、显式作用域、
   状态及可选过期时间。

API 密钥从密钥记录推导 Workspace，忽略调用方的 Workspace 选择器。
公开 Bot/Webhook 路由同样从不透明所属资源而非请求头推导 Workspace。

路由组通过 `@group.group_class(name, path)` 自行注册，并由 `importutil.import_modules_in_pkg` 发现。

## 添加 API 能力

1. 将业务逻辑在 `pkg/api/http/service/`（或所属包）的服务中实现一次，并注册为 Application API 操作：
   `pkg/api/application/service_operations.py` 中的允许列表、
   `operation_docs.py` 中的文档/风险/暴露范围。设计见 `dev-docs/architecture/application-api.md`。
2. 接入应支持它的每个使用方，在 PR 中记录决定：
   `pkg/api/http/controller/groups/` 中的 HTTP 控制器（选择适当的
   `AuthType`）、`pkg/api/mcp/declarative.py` 中的 MCP 工具加 `langbot-mcp-ops` Skill、
   Workspace 助手/LocalAgent 工具、插件暴露范围/权限、
   [`langbot-cli`](https://github.com/langbot-app/langbot-cli) 兼容性，以及工作流：
   暴露范围为 `all` 的 Workspace 操作显示在“Use LangBot”（使用 LangBot）步骤中；
   步骤直接调用的能力是 `pkg/api/application/workflow_operations.py` 中的 Execution API 操作
   （步骤绝不调用服务）。新的步骤类型需要 `workflow/graph.py` 的 CATALOG、`steps.py`、
   `guide.py`、`web/src/app/home/workflows/` 中的编辑器目录/表单，以及
   `pkg/telemetry/usage.py` 中的遥测 `WORKFLOW_STEPS`。
3. 若插件能够调用它，使用
   `uv run python scripts/build/generate_plugin_workspace_api.py` 重新生成 SDK 代理，并更新
   `docs/*/plugin/dev/apis/workspace.mdx` / `permissions.mdx`。
4. 如果维护 OpenAPI 概览，请更新 `dev-docs/service-api-openapi.json`。

## 数据库迁移（Alembic）

同一套迁移支持 SQLite 和 PostgreSQL。文件位于
`src/langbot/pkg/persistence/alembic/versions/`。

```bash
# From project root (needs data/config.yaml)
uv run python -m langbot.pkg.persistence.alembic_runner autogenerate "description"
```

## 规范

- 所有代码注释/文档字符串使用**英语**。后端消息使用 `pkg/i18n` 和全部八种语言目录；
  参见 `AGENTS.md` 的“Backend Message Language”。
- 考虑 toC 和 toB 兼容性及安全。
- 提交格式：`<type>(<scope>): <subject>`（feat/fix/docs/refactor/...）。

## 验证变更

- 从仓库根目录运行 `python3 tools/ci_core_tests.py suggest --base origin/master`，使用实际 PR 基线。
  从覆盖所请求行为的建议开始。差异跨多个组件时查看[针对性测试映射](../../../tests/README.md#find-a-focused-test-for-a-change)。
- 新场景复用 [pytest 夹具](../../../tests/README.md#add-a-scenario)。
  针对重试检查记录的尝试，针对检索或工具结果检查下一次模型输入，针对完成状态检查持久化事件。
  仅最终答案正确可能掩盖被跳过的工具调用。
- 对于已知回归，[列出并运行一个用例](../../../tools/README.md#run-one-regression-case)。
  使用 `regression_report diagnose` 定位首次不匹配，并在重放前检查证据。
  阻塞或未完成的运行仍需验证。
- 建议合并前，运行受影响的[跨组件检查](../../../dev-docs/CROSS_COMPONENT_TESTING.md)。
  新子系统或 Runtime 路径遵循[测试和 CI 接入指南](../../../tools/docs/adding-tests-and-jobs.md)。
  可见浏览器行为使用 `langbot-testing`。

## 另见

- `langbot-plugin-dev` — 插件 SDK / Runtime 开发。
- `langbot-testing` — WebUI/端到端 QA 测试框架（`bin/lbs`）。
- `langbot-deploy` — Docker/compose 部署和配置。
- `langbot-mcp-ops` — 操作 LangBot MCP 服务器。
- [`langbot-cli`](https://github.com/langbot-app/langbot-cli) — `lbctl`，用于管理运行中 Workspace 的独立 Service API 客户端。
