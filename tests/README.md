# LangBot 测试套件

此目录包含 LangBot 后端测试套件，包括单元测试、集成测试、启动 E2E 测试和容器支持的 Box Runtime 测试。

<a id="find-a-focused-test-for-a-change"></a>
## 查找针对变更的测试

`python3 tools/ci_core_tests.py suggest --base origin/master` 检查分支差异、已暂存、未暂存及未跟踪文件。传入实际 PR 基础版本。
对于拟议变更，使用 `--paths src/langbot/pkg/platform/botmgr.py` 代替 `--base`。
命令返回带原因的 JSON 建议。只读取本地引用，绝不执行建议的检查。

在 Linux 上从仓库根目录运行一次 `uv sync --dev --frozen`。
从下方选择一个 pytest 节点并运行 `uv run --no-sync pytest -q -rs <node>`。
对于某个参数变体，使用 `uv run --no-sync pytest --collect-only -qq <node>` 列出 ID，
然后将包含括号的完整 ID 加引号。

| 变更 | Pytest 节点 | 验证内容 |
| --- | --- | --- |
| 脚本化 HTTP 模型 | `tests/unit_tests/provider/test_mock_llm_fault_amplification.py::test_mock_llm_recovery_is_isolated_per_server` | 使用相同场景的两个服务各失败一次、恢复，并仅记录自己的请求。 |
| HTTP 重试预算 | `tests/unit_tests/provider/test_mock_llm_fault_amplification.py::test_http_faults_have_one_shared_retry_budget` | 流式和普通回复的实际请求次数及 429/503 恢复均符合共享预算。 |
| 流中断 | `tests/unit_tests/provider/test_mock_llm_fault_amplification.py::test_partial_progress_never_restarts_retry_budget` | 部分输出后，停滞或断开会抛出错误，只有一次 HTTP 尝试且无最终块。 |
| LocalAgent 超时续期 | `tests/e2e/test_local_runner_fake_provider.py::test_progress_renews_local_agent_tool_loop` | 运行超过原始超时时间，完成两次工具调用，并在 SQLite 中记录延长的截止时间。 |
| 工具结果 | `tests/e2e/test_local_runner_fake_provider.py::test_local_runner_executes_authorized_tool_loop_through_host_action` | 下一次模型请求包含工具结果。工具事件先于消息及运行完成。 |
| RAG 上下文 | `tests/e2e/test_local_runner_fake_provider.py::test_local_runner_retrieves_authorized_rag_context_through_host_action` | 模拟知识库收到预期查询，检索到的文本到达模型。 |
| 客户支持 | `tests/e2e/test_knowledge_customer_journey.py` | 修改退货政策，并通过自动查询与 AgenticRAG 验证到达脚本化模型的证据。使用 LocalAgent、LangRAG 和 AgenticRAG，无向量存储。 |
| 共享服务商并发 | `tests/e2e/test_local_runner_fake_provider.py::test_local_runner_shared_provider_counts_and_group_history` | Token 计数有重叠，八个对话跨两轮保留自己的历史，全部 16 次运行完成。 |
| 定时外部回复 | `tests/e2e/test_external_runners_protocol_e2e.py::test_scheduled_conversation --required-suite external_runner_protocol` | Dify、Coze 和 n8n 接收群组任务或续接私聊。匹配出站指令、用户、持久化 Run 及一个签名回调。需要下方 wheelhouse。 |
| 适配器投递 | `tests/unit_tests/platform/test_line_eba_adapter.py tests/unit_tests/platform/test_openclaw_weixin_client.py tests/unit_tests/platform/test_telegram_eba_adapter.py` | LINE 在监听器结束前确认并推送至预期用户；微信重试传输中返回的端点；Telegram 保持普通回复在原群组，论坛回复在原主题。 |
| 签名 HTTP Bot | `tests/e2e/test_runner_plugin_runtime.py::test_http_bot_plugin_lifecycle` | 检查路由、插件启用及已安装 QA Runner 的回复。 |
| LocalAgent 命令 | `tests/e2e/test_local_agent_commands.py::test_session_model_and_retry` | 检查所选模型及重试时恰好一个额外请求。 |
| Embedding 及记忆 | `tests/e2e/test_longterm_memory_processor.py::test_local_agent_memory_tools_without_pipeline` | 使用确定性 HTTP embedding 验证重启 Core 后的记忆。 |
| 工作流命令 | `tests/e2e/test_workflow_e2e.py::test_workflow_command_and_webhook_triggers` | 检查实际 OneBot 回复及工作流执行。 |
| Docker Box | `tests/integration/box/test_outbox_export.py::test_root_owned_output_exports_from_reused_box_without_cross_run_leaks` | 检查两次运行之间的精确文件字节、所有权及清理。 |
| SQLite 迁移 | `tests/integration/persistence/test_migrations.py::test_populated_historical_data_upgrade_downgrade_upgrade` | 行计数及更新后的插件设置在升级、降级及再次升级后保持。 |

<a id="add-a-scenario"></a>

### 添加场景

- **HTTP** — [`backend = mock_llm(scenarios)`](utils/mock_llm.py) 每次调用启动回环服务器。使用 `mock_llm()` 获取内置故障，或传入[模型到场景映射](../tools/docs/mock-backends.md)。`backend.base_url` 中的 URL 包含 `/v1`。响应后检查 `backend.records(expected=n)`。它等待至少 `n` 条记录并返回全部记录，使额外尝试保持可见。
- **LocalAgent** — 在 `tests/e2e/` 下的同步测试中，使用异步 `probe(ap)` 调用 [`local_agent.run(probe)`](e2e/utils/local_agent.py)。脚本化响应使用 `await inject_llm_model(ap)`，真实 LiteLLM HTTP 使用 `await inject_mock_llm(ap, backend)`。
- **工具** — 使用 `tools = inject_fake_tools(ap, monkeypatch)` 保留 Host schema 转换。像[工具循环及续期测试](e2e/test_local_runner_fake_provider.py)一样检查 `tools.calls` 和下一次模型输入。
- **检索** — `kb = inject_knowledge_base(ap, *texts)` 返回有序块，无文本调用时返回零命中。检查 `kb.retrieve_calls` 和 `model_input_texts(model)`。不要将预期证据放入问题。
- **HTTP Bot** — 在 `tests/e2e/` 中直接请求 [`qa_runner`](e2e/utils/runner_runtime.py)，并解包 `client, token = qa_runner`。fixture 安装 QA 插件。使用 [`send_bot_text`](e2e/utils/http_bot.py) 获得签名回复或异步回执。对于自己的插件，请求 `runner_client`，并使用 `init_and_auth`、`install_plugin` 及 `wait_for_runner`。
- **Box** — 使用 [`async with docker_box(app, tmp_path) as box`](utils/box.py) 实际执行容器。使用 `make_app(logger)` 和 `make_query()` 获得轻量 Host 及具有现有运行绑定的 Query。SDK Runtime 在进程内运行。对于独立 Runtime 及 TCP 文件传输，使用[网络插件契约](e2e/test_network_file_plugin_runtime.py)。
- **状态** — 每次探测启动全新 Core。Runtime 和 SQLite 数据在模块内持久化。为独立对话分配不同 ID。使用 `with local_agent.ledger() as db:` 读取持久化事件。

这些示例无需厂商凭据。Box 示例需要 Docker、`python:3.12-alpine` 镜像及非 root Linux 用户。
LocalAgent 需要含 `plugins/` 的源码 checkout、回环地址及插件 wheel 访问权限。
离线运行时，`LANGBOT_PLUGIN_PYPI_INDEX_URL` 可指向本地软件包索引。

跳过意味着行为未验证。对于更广的验收，选择[跨组件套件](../dev-docs/CROSS_COMPONENT_TESTING.md)，或使用[回归工具](../tools/README.md)进行负载与故障注入。

### 仅每日运行的回归

显式选择器、已安装 Agent Team 测试、失败对照、证据及长时间真实时钟耐久测试见[每日用户旅程](../tools/docs/regression.md#daily-user-journeys-and-real-clock-stability)。
大型跨组件重放在 PR 检查之外运行。

### 外部 Runner 输入及定时投递

在 `plugins/Runner/` 下，使用 Runner 测试环境运行 `python -m pytest tests/test_external_schedule.py tests/test_input_attachment_refs.py::test_host_image_upload`。
Runner 工作流对受影响 PR 使用仓库内 SDK 实际执行这些契约，并在 PR 之外检查已发布 SDK。
图片测试区分旧 Host 的内联负载及新 Host 按引用读取原始附件。

对于已安装插件检查，遵循[外部 Runner 协议](../.github/workflows/external-runner-protocol.yml)预取 wheelhouse。
将 `LANGBOT_PLUGIN_WHEELHOUSE` 设为其绝对路径，并设置 `LANGBOT_EXTERNAL_RUNNER_PROTOCOL_E2E=1`。
在仓库根目录运行上述定时目标。它启动 Core、Runtime 和回环协议模拟器。
每日运行完整协议文件一次，要求全部六个定时对话并记录覆盖率。
针对性重放使用手动仅定时输入。缺失、跳过或失败的定时用例使选定任务失败。

<a id="quality-gate-layers"></a>
## 质量门槛层级

LangBot 对开发者及 CI 使用分层质量门槛系统：

| 层级 | 命令 | 执行内容 | 使用时机 |
|-------|---------|--------------|-------------|
| **快速** | `make test-quick` 或 `bash scripts/test-quick.sh` | Ruff lint + 单元测试 + 冒烟测试 | 每次提交前 |
| **快速集成** | `make test-integration-fast` 或 `bash scripts/test-integration-fast.sh` | SQLite/API/Pipeline 集成（无外部服务） | PR 前、每周 |
| **后端 E2E** | `uv run --python 3.12 pytest tests/e2e -q --tb=short` | 以最小配置启动真实 LangBot 进程 | 发布前、CI |
| **Box 集成** | `uv run --python 3.12 pytest tests/integration/box -q --tb=short` | 真实 Box 沙箱/Runtime 集成 | Box/runtime 变更前、CI |
| **前端 E2E** | `cd web && pnpm test:e2e` | 模拟后端和 Space API 的 Playwright 冒烟测试 | Web 变更前、CI |
| **覆盖率门槛** | `make test-coverage` 或 `bash scripts/test-coverage.sh` | 所有测试并采集覆盖率，阈值：18% | 合并前、CI |
| **本地全量** | `make test-all-local` | 快速 + 集成 + 覆盖率 | 重大变更前 |

**注意**：PostgreSQL 迁移测试及慢测试**不**包含在本地默认门槛中。
它们在独立 CI 工作流运行。前端 Playwright 测试位于 `web/tests/e2e`，记录在 `web/README.md` 中。

### 开发者工作流

```bash
# Daily: Quick self-test
bash scripts/test-quick.sh

# Before PR: Full local gate
make test-all-local

# Or run each layer separately:
bash scripts/test-quick.sh           # ~2 min
bash scripts/test-integration-fast.sh # ~3 min
bash scripts/test-coverage.sh         # ~8 min
uv run --python 3.12 pytest tests/e2e -q --tb=short
uv run --python 3.12 pytest tests/integration/box -q --tb=short
cd web && pnpm test:e2e
```

### 覆盖率基线

当前覆盖率阈值：**18%**
实际覆盖率：**30%**

这是防止覆盖率退化的保守基线，**不**代表最终质量目标。关键模块具有更高覆盖率：
- `pipeline.preproc.preproc`：53%
- `pipeline.process.process`：96%
- `pipeline.respback.respback`：88%
- `telemetry.telemetry`：87%
- `provider.session.sessionmgr`：100%
- `provider.tools.toolmgr`：83%
- `storage.providers.s3storage`：80%

### 源码质量报告

主要全量单元 + 冒烟运行记录行及分支覆盖率，并强制实施 18% **行覆盖率**阈值；
定时运行使用 Python 3.14，PR 及手动运行使用 3.12。
Coverage Gate 仅检查前置任务结果，不重跑测试。`source-quality-reports` 制品包含
覆盖率 JSON/XML 及 Ruff C901 复杂度 JSON/Markdown，包括相对于 PR 基础版本的变更。
复杂度仅报告，不设置通过/失败阈值。

本地生成相同报告：

```bash
uv run pytest tests/unit_tests/ tests/smoke/ --cov=langbot --cov-branch --cov-report=json
uv run python scripts/test-complexity.py --coverage-json coverage.json --base-ref origin/master
```

复杂度范围包括所有 `src/langbot/**/*.py`，含归档内第三方库。
嵌套函数范围重叠；缺失覆盖率报告为未知。测量必须使用同一 checkout 的覆盖率。

## 重要说明

由于流水线模块结构存在循环导入依赖，测试文件使用 `importlib.import_module()` **延迟导入**而非直接导入，确保测试运行时不触发循环导入错误。

## 结构

```
tests/
├── __init__.py
├── factories/                    # Shared test factories
│   ├── __init__.py              # Factory exports
│   ├── app.py                   # FakeApp factory
│   ├── message.py               # Message/query factories
│   ├── provider.py              # FakeProvider factory
│   └── platform.py              # FakePlatform factory
├── integration/                  # Integration tests (real resources)
│   ├── __init__.py
│   ├── api/                     # HTTP API tests
│   │   ├── __init__.py
│   │   └── test_smoke.py        # API smoke tests
│   ├── box/                     # Box runtime and MCP process tests
│   ├── pipeline/                # Pipeline stage-chain tests
│   │   ├── __init__.py
│   │   └── test_full_flow.py    # Full flow integration
│   └── persistence/             # Database/persistence tests
│       ├── __init__.py
│       └── test_migrations.py   # Alembic migration tests
├── e2e/                          # Real LangBot startup E2E tests
│   ├── conftest.py
│   ├── test_startup.py
│   └── utils/
├── smoke/                        # Smoke tests (quick validation)
│   └── test_fake_message_flow.py
├── unit_tests/                   # Unit tests
│   ├── box/                      # Box module tests
│   ├── config/                   # Configuration tests
│   ├── pipeline/                 # Pipeline stage tests
│   │   └── conftest.py          # Shared fixtures and test infrastructure
│   ├── platform/                 # Platform adapter tests
│   ├── plugin/                   # Plugin system tests
│   │   └── test_handler_actions.py # Action handler tests
│   ├── provider/                 # Provider tests
│   │   ├── test_session_manager.py # SessionManager tests
│   │   └── test_tool_manager.py    # ToolManager tests
│   ├── rag/                      # RAG tests
│   │   └── test_file_storage.py   # File/ZIP storage tests
│   ├── storage/                  # Storage tests
│   │   └── test_s3storage.py      # S3StorageProvider tests
│   ├── vector/                   # Vector tests
│   │   └── test_vdb_filter_conversion.py # VDB filter tests
│   └── telemetry/                # Telemetry tests (rewritten)
├── utils/                        # Test utilities
│   ├── __init__.py
│   └── import_isolation.py      # sys.modules isolation for circular imports
└── README.md                     # This file
```

## 测试工厂

`tests/factories/` 包提供可复用测试工厂：

```python
from tests.factories import (
    FakeApp,          # Mock application
    FakeProvider,     # Fake LLM provider
    FakePlatform,     # Fake platform adapter
    text_query,       # Create text query
    group_text_query, # Create group query
    command_query,    # Create command query
)

# Create fake app
app = FakeApp()

# Create query with text
query = text_query("hello world")

# Create fake provider that returns specific response
provider = FakeProvider().returns("test response")

# Create fake platform for outbound capture
platform = FakePlatform()
await platform.reply_message(query.message_event, reply_chain)
outbound = platform.get_outbound_messages()
```

全部可用工厂见 `tests/factories/__init__.py`。

## 测试架构

### Fixture（`conftest.py`）

测试套件使用集中 fixture 系统，提供：

- **MockApplication**：包含所有依赖的 Application 对象综合 mock
- **Mock 对象**：预配置的 Session、Conversation、Model、Adapter mock
- **样本数据**：可直接使用的 Query 对象、消息链及配置
- **辅助函数**：创建结果及通用断言的工具

### 设计原则

1. **隔离**：各测试独立，不依赖外部系统
2. **模拟**：模拟全部外部依赖以保证测试快速可靠
3. **覆盖**：覆盖正常路径、边界用例及错误条件
4. **可扩展性**：复用现有 fixture，便于新增测试

关于真实编译 CLI、锁定的官方插件身份辅助函数及嵌入 SeekDB 的 CI 任务，包括本地前置条件及验证边界，见[已配置的依赖契约](../dev-docs/DEPENDENCY_CONTRACT_TESTS.md)。

## 运行测试

### 开发者快速自测

用于没有真实服务商密钥时的本地分支验证：

```bash
make test-quick
```

或

```bash
bash scripts/test-quick.sh
```

这会运行：
1. Ruff lint 检查
2. 单元测试
3. 冒烟测试

适用于提交前快速验证。

### 使用测试运行脚本（推荐用于全量覆盖）

```bash
bash run_tests.sh
```

此脚本自动：
- 激活虚拟环境
- 必要时安装测试依赖
- 运行测试并采集覆盖率
- 生成 HTML 覆盖率报告

### 手动执行测试

#### 运行全部单元测试
```bash
uv run pytest tests/unit_tests/ --cov=langbot --cov-report=xml --cov-report=term
```

#### 运行特定测试模块
```bash
uv run pytest tests/unit_tests/pipeline/ -v
```

#### 运行特定测试文件
```bash
uv run pytest tests/unit_tests/pipeline/test_bansess.py -v
```

#### 运行并采集覆盖率
```bash
uv run pytest tests/unit_tests/pipeline/ --cov=langbot --cov-report=html
```

#### 运行特定测试
```bash
uv run pytest tests/unit_tests/pipeline/test_bansess.py::test_bansess_whitelist_allow -v
```

### 使用标记

```bash
# Run only unit tests
uv run pytest tests/unit_tests/ -m unit

# Run only integration tests
uv run pytest tests/integration/ -m integration

# Run integration tests excluding slow ones
uv run pytest tests/integration/ -m "not slow" -q

# Skip slow tests
uv run pytest tests/unit_tests/ -m "not slow"
```

### 运行集成测试

集成测试使用实际数据库/网络资源验证真实系统行为。

```bash
# Run all integration tests (excluding slow ones)
uv run pytest tests/integration/ -m "not slow" -q

# Run SQLite migration integration tests
uv run pytest tests/integration/persistence/test_migrations.py -q --tb=short

# Run API smoke integration tests
uv run pytest tests/integration/api/test_smoke.py -q

# Run pipeline full-flow integration tests
uv run pytest tests/integration/pipeline/test_full_flow.py -q

# Run with verbose output
uv run pytest tests/integration/ -v
```

注意：集成测试使用：
- 持久化测试使用临时数据库（tmp_path）
- API 测试使用模拟 app/服务（无真实服务商/平台）
- 流水线测试使用模拟 Runner/服务商（无真实 LLM API）
- 不需要外部服务

### 本地运行迁移测试

SQLite 迁移测试无需任何外部依赖即可在本地运行：

```bash
# SQLite migration tests (uses tmp_path, no external DB needed)
uv run pytest tests/integration/persistence/test_migrations.py -q --tb=short
```

PostgreSQL 迁移测试需要外部 PostgreSQL 数据库：

```bash
# PostgreSQL migration tests (requires PostgreSQL service)
# Tests are marked as slow and skipped if TEST_POSTGRES_URL is not set
TEST_POSTGRES_URL=postgresql+asyncpg://user:pass@localhost:5432/test_db \
    uv run pytest tests/integration/persistence/test_migrations_postgres.py -q --tb=short

# Or skip by default (no PostgreSQL available)
uv run pytest tests/integration/persistence/test_migrations_postgres.py -q --tb=short
# Output: SKIPPED (TEST_POSTGRES_URL not set)
```

注意：PostgreSQL 测试**不**包含在快速集成门槛中，因为它们：
- 需要外部 PostgreSQL 服务
- 标记为 `@pytest.mark.slow`
- 需要 `TEST_POSTGRES_URL` 环境变量

独立 **PostgreSQL Contract Tests** 任务配置一次性数据库，用于流水线准入、RAG 恢复、迁移收敛及时间戳/租约契约。
范围、本地命令及剩余可选前置条件见 [PostgreSQL 契约指南](../dev-docs/POSTGRES_CONTRACT_TESTS.md)。

CI 工作流 `.github/workflows/test-migrations.yml` 运行：
- `test-migrations-sqlite` 任务中的 SQLite 测试（快速，无外部服务）
- `test-migrations-postgres` 任务中的 PostgreSQL 测试（使用 PostgreSQL 服务容器）

### 本地运行流水线集成测试

流水线全流程集成测试验证真实阶段交互：

```bash
# Run pipeline integration tests (uses fake runner, no real LLM API)
uv run pytest tests/integration/pipeline/test_full_flow.py -q --tb=short

# Run with coverage for pipeline modules
uv run pytest tests/integration/pipeline \
    --cov=langbot.pkg.pipeline.preproc.preproc \
    --cov=langbot.pkg.pipeline.process.process \
    --cov=langbot.pkg.pipeline.respback.respback \
    --cov-report=term -q
```

这些测试：
- 使用 `FakeRunner` 类模拟 LLM 响应，无真实 API 调用
- 导入真实 `PreProcessor`、`MessageProcessor`、`SendResponseBackStage` 阶段
- 验证阶段链：PreProcessor → Processor → SendResponseBackStage
- 测试 prevent_default、异常处理及完整消息流
- 不需要真实 LLM 服务商密钥

### 运行后端 E2E 启动测试

后端 E2E 测试启动真实 LangBot 进程，使用生成的最小
`data/config.yaml`、SQLite 数据库、本地存储及嵌入式 Chroma 路径。
不需要服务商密钥或外部服务。

```bash
uv run --python 3.12 pytest tests/e2e -q --tb=short
```

这些测试验证启动编排、迁移、API 路由注册及最小无 LLM 启动路径。
E2E 进程管理器关闭子进程启动时的环境代理变量，并使用直连 localhost HTTP 客户端，
因此本地代理设置不应影响健康检查。

### 运行 Box 集成测试

Box 集成测试实际执行真实沙箱运行时路径，包括命令执行、会话持久化、
托管进程 WebSocket 附加及清理行为。

```bash
uv run --python 3.12 pytest tests/integration/box -q --tb=short
```

这些测试要求可用的 Docker 或 Podman Runtime。
在 CI 中，专门 Box 集成任务在运行测试前检查 Docker 可用性。

### 运行前端 E2E 测试

前端 E2E 测试位于 `web/tests/e2e`，使用 Playwright。
它们启动 Vite，模拟 LangBot 后端与 Space API，因此无需后端进程。

```bash
cd web
pnpm test:e2e
```

### 已知问题

部分测试可能遇到循环导入错误。这是当前模块结构的已知问题。
测试基础设施旨在通过延迟导入规避它；若遇到问题：

1. 确保从项目根目录运行
2. 确保已安装依赖：`uv sync --dev`
3. 先尝试运行简单测试，验证测试基础设施正常工作

## CI/CD 集成

在以下情况自动运行测试：
- 打开 Pull Request
- Pull Request 标记为可审查
- 推送至 PR 分支
- 推送至 master/develop 分支

Core 要求 Python 3 中的 3.11.5 或更高版本。
每日运行测试 3.11 和 3.14，独立 SDK 测试 3.10 和 3.14。
上海时区周日、手动全量运行及兼容性 PR 也包含中间版本。
见[验收矩阵](../dev-docs/CROSS_COMPONENT_TESTING.md)。
启动 E2E 及 Box 集成测试在单独 Python 3.12 任务中运行，因为它们实际执行进程/容器行为，而非纯 Python 兼容性。
前端 Playwright 冒烟测试在 `.github/workflows/frontend-tests.yml` 中运行。

## 新增测试

### 1. 对于新的流水线阶段

创建新测试文件 `test_<stage_name>.py`：

```python
"""
<StageName> stage unit tests
"""

import pytest
from langbot.pkg.pipeline.<module>.<stage> import <StageClass>
from langbot.pkg.pipeline import entities as pipeline_entities


@pytest.mark.asyncio
async def test_stage_basic_flow(mock_app, sample_query):
    """Test basic flow"""
    stage = <StageClass>(mock_app)
    await stage.initialize({})

    result = await stage.process(sample_query, '<StageName>')

    assert result.result_type == pipeline_entities.ResultType.CONTINUE
```

### 2. 对于额外 fixture

向相应的 `conftest.py` 添加新 fixture：

```python
@pytest.fixture
def my_custom_fixture():
    """Description of fixture"""
    return create_test_data()
```

### 3. 对于测试数据

使用 `conftest.py` 中的辅助函数：

```python
from tests.unit_tests.pipeline.conftest import create_stage_result, assert_result_continue

result = create_stage_result(
    result_type=pipeline_entities.ResultType.CONTINUE,
    query=sample_query
)

assert_result_continue(result)
```

## 最佳实践

1. **测试命名**：使用描述性名称，解释正在测试的内容
2. **Arrange-Act-Assert**：清晰按准备、执行和验证组织测试
3. **每项测试一个断言**：各项测试专注单一行为
4. **适当模拟**：模拟外部依赖，而非被测试代码本身
5. **使用 fixture**：通过 fixture 复用通用测试数据
6. **记录测试**：添加 docstring，说明各测试验证的内容

## 故障排查

### 导入错误
确保已使用开发模式安装软件包：
```bash
uv sync --dev
```

### 异步测试失败
确保异步测试使用 `@pytest.mark.asyncio` 装饰器。

### Mock 不生效
检查模拟层级是否正确，异步函数是否使用 `AsyncMock`。

## 手动 Box 基准测试

### 比较助手 Box 驻留情况

在固定 Linux 主机上运行手动 HTTP/Docker 基准。
需要 Docker 访问权限、本地 `python:3.12-alpine` 镜像，以及各自安装了匹配仓库内 SDK 的两个 checkout。
将 `baseline` 和 `candidate` 设为其绝对路径，将 `evidence` 设为新的输出目录。
每种策略启动五个隔离的回环 Core，带 SQLite 数据库、真实助手及 Docker 容器，
并使用确定性的 OpenAI 兼容模型回复。

```bash
harness="$candidate/tests/e2e/benchmark_assistant_box_lifecycle.py"
mkdir -p "$evidence"
pids=()
for policy in ttl early; do
    checkout="$candidate"
    if [[ "$policy" == ttl ]]; then checkout="$baseline"; fi
    (
        cd "$checkout"
        PYTHONPATH="$checkout" uv run --frozen --group dev python "$harness" \
            --policy "$policy" --output "$evidence/$policy"
    ) &
    pids+=("$!")
done
result=0
for pid in "${pids[@]}"; do wait "$pid" || result=1; done
exit "$result"
```

比较每种策略的 `summary.json`。
短时突发包括首次冷启动轮次及接下来相隔 250 毫秒的七个轮次。
最后一次响应后，每个副本等待 635 秒挂钟时间，以便基线的 600 秒 TTL 及回收器节奏到期。
下一轮回读同一文件。
最后一对重叠对话验证先结束者是否为对方保留共享 Box。

延迟涵盖从 HTTP 轮次请求到正确最终响应。
Docker start/die 时间戳决定按阶段边界裁切的容器秒数。
长等待阶段包含最后一次短响应至恢复响应之间的时间。
其分母为五个恢复轮次；nearest-rank P95 为最大值。
每 1,000 轮的归一化秒数描述此请求模式，不衡量服务商计费。
每副本测量及 Docker 事件与摘要一同保存。

### 检查 E2B 服务商暂停及恢复行为

为测试账号设置 `E2B_API_KEY`、`E2B_API_URL`、`E2B_SANDBOX_URL`，必要时设置 `E2B_TEMPLATE`。
下方检查使用一个带标签的沙箱、两个并发助手轮次及经过认证的 Box RPC。
检查服务商运行和暂停状态，在恢复后从同一沙箱回读相同的 128 字节，并检查清理。
Box 集成 CI 还针对本地 HTTP 测试服务器实际执行 E2B Python SDK。

```bash
LANGBOT_FILE_TRANSFER_BACKEND=e2b uv run --frozen pytest -qs \
  sdk/tests/e2e/test_box_file_transfer_live.py::test_durable_turn_sleeps_and_reopens_files
```
