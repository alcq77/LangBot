# AGENTS.md

此文件指导在 LangBot 主仓库中工作的代码 Agent。`CLAUDE.md` 是指向此文件的符号链接；编辑 `AGENTS.md`。

进行非简单的后端、前端、Runtime、插件、Box、MCP、持久化或 SDK（`sdk/`）变更之前，先阅读 `ARCHITECTURE.md`。此文件是工作清单；`ARCHITECTURE.md` 是系统地图。

<a id="repository-layout"></a>
## 仓库布局

这是单体仓库：Core、WebUI、公开文档、插件 SDK、官方插件及 Agent 技能共享同一 checkout，但不共享同一次发布。

| 路径 | 内容 | 说明 |
| --- | --- | --- |
| `src/langbot/` | Core 后端（Quart、`pkg/api`、`pkg/platform`、`pkg/pipeline`、`pkg/plugin` 等） | Python `>=3.11,<4.0`，由 `uv` 管理。 |
| `web/` | WebUI：Vite + React Router 7 + shadcn/ui + Tailwind | `pnpm`；开发服务器 `3000`，后端 `5300`。 |
| `docs/` | **公开用户/开发者文档**，发布于 https://langbot.app/docs/ | Fumapress、Node.js 24、`zh`/`en`/`ja` 三套目录。为用户和插件作者撰写，保持三种语言同步。 |
| `dev-docs/` | 面向维护者和 Agent 的**内部设计说明、契约、审查与测试报告** | 不发布。`architecture/`（Application API、i18n 等）、`event-based-agents/`（标准事件/平台 API 及各适配器记录）、`review/`、OpenAPI 快照。 |
| `sdk/` | 插件 SDK、`lbp` CLI、Plugin Runtime（`lbp rt`）及 Box Runtime（`lbp box`），作为 `langbot-plugin` 发布至 PyPI | 独立包（Python `>=3.10`、hatchling），拥有独立测试/CI（`sdk-*.yml`）及通过 `sdk/vX.Y.Z` 标签发布的版本。Core 源码安装通过 `uv` 使用 `sdk/`；独立 Core PyPI 包保留精确已发布依赖。见 `sdk/AGENTS.md` 和 `sdk/RELEASING.md`。 |
| `plugins/` | 官方插件（`Runner/`、`KnowledgeEngine/`、`misc/`），由 `plugins/catalog.json` 索引 | 独立软件包、CI 及 Marketplace 发布；永不捆绑到 Core 制品。见 `plugins/AGENTS.md`。 |
| `skills/` | Agent 技能（`skills/skills/<name>/SKILL.md`）及 `lbs` QA 测试工具 | LangBot Agent 技能的唯一事实来源。见 `skills/AGENTS.md`。 |
| `tests/` | Core 单元、集成、E2E 及手动测试 | |
| `tools/` | 回归测试工具、契约、配置及 fixture | 见 `tools/README.md`。 |
| `scripts/` | 维护脚本，包括目录导出与 SDK 代码生成 | |
| `docker/`、`packaging/`、`examples/`、`res/` | 部署清单、发行版软件包、集成示例、静态资源 | |

按读者选择 `docs/` 或 `dev-docs/`：用户或插件作者所需的内容放在 `docs/`；设计依据、内部契约及证据放在 `dev-docs/`。
不要在两者之间重复内容，改用链接。原 `langbot-app/langbot-docs`、`langbot-app/langbot-plugins` 和 `langbot-app/langbot-plugin-sdk` 仓库为归档：绝不编辑或将其作为目标。

相关仓库：[`langbot-cli`](https://github.com/langbot-app/langbot-cli)（`lbctl`，Service API 客户端）。

其他参考：开发环境 `docs/zh/develop/dev-config.mdx`、Plugin Runtime 调试 `docs/zh/develop/plugin-runtime.mdx`、API 密钥认证 `dev-docs/API_KEY_AUTH.md`、Box 内部结构 `dev-docs/review/box-architecture.md`。

<a id="essential-commands"></a>
## 基本命令

```bash
uv sync --dev
uv run main.py
uv run pre-commit install

cd web && pnpm install && pnpm dev   # pnpm build / pnpm lint / pnpm test:e2e
cd docs && npm ci && npm run dev
```

为快速获得反馈，在仓库根目录运行 `python3 tools/ci_core_tests.py suggest --base origin/master`（使用实际 PR 基础版本，或 `--paths <files...>`）。
选择实际覆盖所请求行为的最小检查。[针对性测试索引](tests/README.md#find-a-focused-test-for-a-change)链接 `mock_llm`、`local_agent`、`qa_runner`、检索及 Docker Box 的可运行示例。
除回复外，还检查请求序列、工具调用或持久化状态。

针对已有全栈行为，[列出并运行一个用例](tools/README.md#run-one-regression-case)。
读取 `regression_report diagnose` JSON 查看失败及重放命令。单个用例仅覆盖该行为。
推荐合并前运行受影响的[验收路径](#before-merge-acceptance)。

更广泛的检查在 Linux 上运行，以匹配 CI（Windows 上通过 WSL3 的 `wslc` 使用 Linux 容器）。

```bash
uv run pytest tests/unit_tests -q
uv run pytest tests/integration -q
uv run pytest tests/integration/persistence -q
uv run pytest tests/manual/mcp_smoke.py
uv run pytest tools/tests -q                              # quality/CI tool tests
```

可复用独立开发/QA 工具（优先于临时模拟服务或临时日志脚本使用；完整目录见 `tools/README.md`）：

```bash
uv run python -m tools.runners.mock_llm --port 18080 --record /tmp/mock.jsonl   # zero-token OpenAI mock LLM
python3 -m tools.runners.log_scan --input /path/to/core.log --findings-json     # pure-stdlib log anomaly scan
uv run python -m tools.runners.control_plane_probe --backend-url "$LANGBOT_BACKEND_URL"
uv run python -m tools.runners.mutation_audit --target <file.py> --test-cmd "pytest -q <test.py> -x" --output .qa/mutation
python scripts/gates/check_tools_boundaries.py                                  # enforce tools/ 4-layer DAG
```

<a id="before-merge-acceptance"></a>
## 合并前验收

Agent 推荐合并前必须选择并运行覆盖变更边界的现有验收路径。先参考[测试资产索引与证据清单](dev-docs/CROSS_COMPONENT_TESTING.md#test-assets-for-developers-and-agents)。
仅 PR 单元/冒烟检查不足以证明跨组件行为。[跨组件测试指南](dev-docs/CROSS_COMPONENT_TESTING.md)列出命令及环境要求：

- 共享 SDK 实体、API 或 Runtime 协议：使用仓库内 SDK 及具有代表性的官方插件使用方测试 Core，保留其声明的 SDK 支持及已发布 SDK 检查。
- 文件传输、安装授权或 Box 路由：完整的 HTTP → 已安装 Plugin Runtime Runner → Box → HTTP 文件投递，以及受影响的真实 Box 后端。
- 技能/内容持久化：PostgreSQL/MinIO 发布与媒体契约、受限角色 RLS、两个 Core 进程并进行重启和缓存移除。

功能 PR 自行负责测试及 CI 任务接线：添加新子系统、路由族或运行时路径时，增加其 E2E/回归测试，
更新 `tools/ci_core_tests.py` 和 `.github/actions/classify-test-changes/classify.py`，并遵循
[tools/docs/adding-tests-and-jobs.md](tools/docs/adding-tests-and-jobs.md) 中记录的 CI 工作流不变量（禁用遥测、JUnit 验证、`log_scan`）。
按行为变更选择，不要机械地运行每个后端。缺少环境、未运行用例及 skip/xfail 均为未验证验收，不是通过。
在 PR 中记录候选 SHA、SDK 来源/版本、实际后端/服务配置（不含秘密）、命令、结果及未测试范围。
使用获批准的开发者 Linux 环境；开发者自测不等于在 Agent 的 Mac 上运行。
这些是验收说明，不是分支保护、必需检查或分支新鲜度规则的变更。

<a id="sdk-work-sdk"></a>
## SDK 工作（`sdk/`）

Core 在软件包元数据中声明 `langbot-plugin==X`，并在 `uv sync` 时将其解析为可编辑的本地 `sdk/` 源码。
checkout、Docker、发布 ZIP 及 fnOS 均携带此源码，因此协调的 Core/SDK 变更不需要事先发布 SDK。
独立 Core PyPI 安装仍解析已发布依赖。变更 SDK 契约（共享实体、插件 API、action 协议、`lbp rt`、`lbp box`）时，
在同一 PR 中变更 `sdk/` 与 Core 桥接，并共同测试：

```bash
uv sync --dev
uv run main.py                                 # add --standalone-runtime / --standalone-box
uv run lbp rt                                  # or: lbp box, for standalone debugging
cd sdk && uv run pytest -q                     # SDK's own environment (Python >=3.10)
```

CI 与此一致：Core 任务使用同一本地源码，`sdk-tests.yml` 单独测试 SDK，
主要 Core 任务证明仓库内 SDK 来源，并保留受影响的跨组件契约。
官方插件检查保留独立的已发布 SDK 与候选 SDK 路径。
发布独立 Core PyPI 包之前，先发布 SDK（`sdk/vX.Y.Z` 标签 → PyPI），更新 Core 的锁定版本并通过 `scripts/build/check_sdk_release_pin.py`。
Docker/源码部署不需要此 SDK 发布。绝不为 SDK 创建 GitHub Release。详情：`sdk/RELEASING.md`。

`data/config.yaml` / `src/langbot/templates/config.yaml` 中的配置键：
`plugin.runtime_ws_url`（Docker 默认 `langbot_plugin_runtime:5400/control/ws`）、
`box.enabled` / `box.backend` / `box.runtime.endpoint`（Docker 默认 `langbot_box:5410`）、`api.global_api_key`。

<a id="change-rules"></a>
## 变更规则

- 新 schema 变更使用 `src/langbot/pkg/persistence/alembic/versions/` 下的 Alembic。LangBot 4.x 不支持升级 3.x 数据库。
- 平台适配器仅转换平台协议；流水线及业务逻辑属于 `pkg/pipeline/` 或服务。
- 模块边界（`scripts/gates/module_graph.json`）：跨 `src/langbot/pkg/` 的运行时导入必须遵循层级方向（`foundation` -> `infrastructure` -> `domain` -> `orchestration` -> `interface` -> `bootstrap`），并避免 `private_submodules`；将仅用于类型的引用放在 `if typing.TYPE_CHECKING:` 下，绝不向仅允许缩减的 `legacy_upward_depends_on` 添加条目。使用 `python scripts/gates/check_module_graph.py` 验证。
- 对动态导入和通过 `ap` 访问的服务应用相同依赖方向。下层需要上层实现时，在启动时注入窄接口。通过公开接口读取其他管理器，包括指标。
- 将操作特定决策保留在[注册与适配器](dev-docs/architecture/application-api.md#where-to-put-operation-policy)中。使用现有策略的新操作不应要求编辑通用派发器。运行 `python scripts/gates/test_check_module_graph.py` 检查派发边界。
- 存储边界：SQLite/PostgreSQL 方言、驱动、`.dialect.name` 检查、方言 SQL 函数及原始 `get_db_engine().connect()/begin()` 保留在 `src/langbot/pkg/persistence/` 内；HTTP 控制器必须通过服务，而非导入 `sqlalchemy` 或 `pkg/persistence`。
- 架构债务清理：移除旧版向上依赖边或存储边界违规时，在同一 PR 中从 `scripts/gates/module_graph.json`（`legacy_upward_depends_on`）或存储棘轮基线删除其条目。
- 对话负载列（包括新增列）必须使用 `MediaReferenceText`，仅持久化图像引用。见[媒体持久化契约](ARCHITECTURE.md#persistence-and-configuration)。
- 交互式会话列表使用 `SessionSummaryReader` 仅读取 `monitoring_sessions`；`SessionSummaryWriter` 在源事务中维护摘要。历史初始化必须在写入器启动前完成，绝不可在请求或应用后台任务中执行。遵循[对话摘要契约](ARCHITECTURE.md#conversation-summary-boundary)，保持 `uv run pytest --required-suite session_summary` 通过。
- 用户可见行为变更在同一轮中更新 `docs/`（zh/en/ja）；内部契约变更更新相应 `dev-docs/` 说明。
- 实例 `/llms.txt`（`pkg/api/http/controller/llms_txt.py`）由运行中的 Core 生成，仅索引 Agent 入口；操作指导保留在 `docs/` 并链接。添加、移动或移除面向 Agent 的入口（Service API 发现路由、API 密钥请求头、`/mcp` 挂载、密钥获取方式）时，在同一 PR 更新 `AGENT_ENDPOINTS` 或文本；若列出的路由消失，`tests/unit_tests/api/http/test_llms_txt.py` 会失败。
- 公开产品文案（README 文件、文档主页和功能页、`docs.json` 描述、`context7.json`、MCP `INSTRUCTIONS`）遵循 [`langbot-marketing/skills/langbot-positioning`](https://github.com/langbot-app/langbot-marketing/tree/main/skills/langbot-positioning) 中的定位（私有；Multica Workspace 技能 `langbot-positioning`）。`README.md` 和 `README_CN.md` 是源文档；变更时在同一 PR 更新其他 `README_*.md` 译文。
- 代码注释及 docstring 必须为英文。提交消息格式：`<type>(<scope>): <subject>`。
- 注意兼容性和安全性；LangBot 同时服务自托管/社区及 toB 部署。

<a id="unified-api-workspace-and-execution-api"></a>
## 统一 API（Workspace 和 Execution API）

`src/langbot/pkg/api/application/` 是独立于传输的业务边界。设计：[Application API 基础](dev-docs/architecture/application-api.md)。

- **Workspace 操作**（`ap.application_api`）：明确且版本化的操作 ID 目录，例如 `pipeline.list`，各自含权限、主体、副作用、流式模式及输入/输出 schema。服务操作在 `service_operations.py` 中列入白名单；标签、摘要、风险（read/write/high）及暴露级别（`none` / `assistant` / `all`）位于 `operation_docs.py`。公开服务方法在列入清单前不是操作。
- **Execution 操作**（`execution.py` 中的 `ExecutionAPI`）：已安装插件或运行中的 Runner 可以调用的动作（模型、RAG、工具、回复、`send_message`、`call_platform_api`、状态、Box/文件），绑定可信安装与运行。

添加或变更 Workspace 能力时：

1. 在服务层实现一次并注册为操作；不要为各使用方编写重复业务逻辑。Workspace 身份仅来自可信 `RequestContext`，绝不来自参数。
2. 决定并在 PR 中说明每个使用方如何支持该能力：
   - **HTTP** 路由与响应映射（`pkg/api/http/`）；
   - **MCP** 工具（`pkg/api/mcp/server.py`）以及 `langbot-mcp-ops` 技能；
   - **Workspace 助手**及 LocalAgent 工具，包括新 Agent/Pipeline 的默认工具集。助手通过 `workspace_search` 查找操作，其命中结果携带从输入 schema 生成的调用签名，所以新操作无需助手代码。模型正确调用所必须知道的信息（前置条件、关键字段、常见错误）放在其 `operation_docs.py` 描述中，多步任务手册放在 `assistant_skill_catalog/` 下的内置 Skill 中，绝不放进助手 system 提示词；
   - **插件**：暴露级别、主体、风险、通配符资格及插件必须声明的清单权限；
   - **工作流**：暴露级别为 `all` 的 Workspace 操作出现在“Use LangBot（使用 LangBot）”步骤中；Execution 操作在 `workflow_operations.py` 中基于 `capabilities.py` 添加。步骤绝不直接调用服务或管理器。
   - **`lbctl`** 在 `langbot-cli` 中的兼容性。
   现有 HTTP/MCP 入口仍在迁移至此边界；不要在旁边添加第二套实现。
3. 如果插件可见目录发生变更，使用 `uv run python scripts/build/generate_plugin_workspace_api.py` 重新生成 SDK 类型化代理（写入 `sdk/src/langbot_plugin/api/proxies/workspace_domains.py`；`--check` 检测漂移），并随 SDK 版本发布。
4. 操作、风险或权限发生变更时，更新 `docs/*/plugin/dev/apis/workspace.mdx` 和 `permissions.mdx`。
5. 通过每种采用的传输验证：访问拒绝、资源缺失、无效输入、取消和秘密处理。

插件/运行可调用动作属于 `ExecutionAPI` 目录；绝不添加绕过安装授权、运行绑定或冻结运行资源的旁路。
实例管理、登录、公开入站、OAuth 回调和 Runtime 握手保留在目录之外。

<a id="platform-adapters-standard-events-and-apis"></a>
## 平台适配器：标准事件与 API

EBA 适配器位于 `src/langbot/pkg/platform/adapters/<platform>/`。
`pkg/platform/sources/` 包含旧版单文件适配器且已**冻结**：不要更新、修复或扩展，绝不在其中新增适配器。
新平台及全部适配器工作进入 `adapters/<platform>/`（对于仅存在于 `sources/` 的平台，应迁移它而非修补旧版）。
标准定义：`dev-docs/event-based-agents/01-event-system.md`（事件）及 `02-platform-api.md`（实体与 API），在 SDK 的 `langbot_plugin/api/entities/builtin/platform/` 下实现。

- 首先对齐标准定义。只要语义匹配，即使平台名称或形态不同，也将原生事件映射到标准事件（`message.received`、`message.edited`、`group.member_joined`、`bot.muted` 等），原生操作映射到标准 API（`send_message`、`reply_message`、`get_group_info` 等）。仅对无标准等价项的能力使用 `platform.specific` 事件和 `call_platform_api` 动作。
- 在发明新消息/API 之前扩展现有标准消息/API（例如 Slack 线程利用标准消息 API）。
- 仅对跨平台共有的能力提出新标准事件/API。作为整体变更：SDK 实体/事件、`01`/`02` 支持矩阵、每个受影响适配器、`docs/*/plugin/dev/apis/platform.mdx` 以及暴露该能力的 ExecutionAPI/Workspace 使用方。
- `manifest.yaml` 必须与实现匹配：`supported_events`、`supported_apis.required` / `optional` 和 `platform_specific_apis`。未实现的可选 API 抛出 `NotSupportedError`；绝不静默空操作。
- 按 `acceptance-checklist.md` 将每个适配器记录至 `dev-docs/event-based-agents/adapters/<platform>.md`。工作流程：`langbot-eba-adapter-dev` 技能。

<a id="plugin-development"></a>
## 插件开发

- SDK、`lbp` CLI 及 Plugin Runtime：`sdk/`（包 `langbot-plugin`）。作者文档：`docs/en/plugin/dev/`（`basic-info`、`permissions`、面向 EventListener、Command、Tool、Runner、KnowledgeEngine、KnowledgeRetriever、Parser、Page、Webhook 的 `components/*`，以及面向 common、messages、platform、workspace、agent-run、llm-requests、pipeline-events 的 `apis/*`）。
- API 目录：插件通过 `self.plugin.workspace.<domain>.<op>()`（Runner：`ctx.api.workspace`）调用 Workspace 操作，仅限 `spec.permissions` 声明并由成员授权的操作。`self.plugin.workspace.list()` 在运行时返回已授权目录；完整目录来自 `ApplicationAPI.operation_catalog()` 和 `scripts/build/export_execution_catalog.py`。Runner 仅向模型暴露 `ctx.resources.workspace_operations`。
- 参考实现：`plugins/`（从 `plugins/catalog.json` 开始；`misc/HelloPlugin` 为最小示例，`Runner/LocalAgent` 为完整 Runner）。
- 工作流及常见问题：`langbot-plugin-dev` 技能。发布规则：`plugins/RELEASING.md`。

<a id="backend-message-language"></a>
## 后端消息语言

- LangBot 所有的错误、通知及默认回复使用所属 Workspace 的 `message_language`（默认 `en_US`），与 WebUI 语言独立，从可信 Workspace/机器人上下文解析，按请求/任务/回调隔离。
- 使用 `pkg/i18n` 的 `t()`，采用稳定英文模板与命名参数；将键及占位符添加至全部九个目录（`en_US`、`zh_Hans`、`zh_Hant`、`ja_JP`、`es_ES`、`ru_RU`、`th_TH`、`vi_VN`、`pt_BR`）。可配置 Pipeline 通知通过 `pipeline_notice()`。
- 绝不翻译原始服务商/插件诊断、协议值或机器可读代码，也绝不使用子字符串替换。仅中国地区适配器和字段验证诊断例外。
- 详情及测试：[后端消息语言](dev-docs/architecture/backend-i18n.md)。

<a id="runtime-pitfalls"></a>
## Runtime 常见问题

- 本地 stdio Plugin Runtime 断开时不会自动重连；该路径中断时重启 LangBot。
- `5400`/`5401` 上的孤立 Runtime 进程经常破坏插件调试。
- 标准仓库根目录 `uv sync` 和 `uv run` 使用 `sdk/`。已发布 SDK 兼容性检查使用隔离环境。
- Box 误报“no backend”通常意味着 Docker 正在运行，但当前用户缺少 Docker socket 权限。
- 不要混淆 LangBot 连接的外部 MCP 服务器（`pkg/provider/tools/loaders/mcp.py`）与 LangBot 自身的 `/mcp` 服务器（`pkg/api/mcp/`）。

<a id="principles"></a>
## 原则

- 保持简单直接（KISS）。
- 如无必要，不增实体。
- 八荣八耻

    以瞎猜接口为耻，以认真查询为荣。
    以模糊执行为耻，以寻求确认为荣。
    以臆想业务为耻，以人类确认为荣。
    以创造接口为耻，以复用现有为荣。
    以跳过验证为耻，以主动测试为荣。
    以破坏架构为耻，以遵循规范为荣。
    以假装理解为耻，以诚实无知为荣。
    以盲目修改为耻，以谨慎重构为荣。
