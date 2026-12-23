# 开发者与 Agent 指南：使用 QA 工具及接入 CI 作业

开发 LangBot 功能时，**该功能 PR 自身负责测试及 CI 作业接入**。不要将端到端测试、按变更选择测试的路由或 CI 作业留给 QA 后续补做；已有独立工具时，不要编写一次性的模拟 LLM 服务器或临时日志 grep 脚本。

## 1. 用于本地开发与自测的独立工具

从仓库根目录使用项目 Python 环境（`.venv` / `uv run`）运行：

| 需求 | 独立命令 | 说明 |
| --- | --- | --- |
| 零 token OpenAI 兼容模拟 LLM（支持流式、工具调用、故障） | `python -m tools.runners.mock_llm --port 18080 --record /tmp/mock.jsonl` | 将服务商基础 URL 指向 `http://127.0.0.1:18080/v1`，模型为 `mock-chat`（或加载 `--e2e-fixture tools/fixtures/mock_llm/e2e_local_agent.json`）。 |
| 扫描后端日志中的错误 / traceback / 5xx | `python -m tools.runners.log_scan --input /path/to/core.log --findings-json` | `--findings-json` 模式仅依赖标准库（无须 PyYAML）。门禁检查添加 `--allowlist tools/log_scan_allowlist.yaml --strict`。 |
| 探测真实 `/healthz` 与 `/api/v1/system/info` 延迟及契约 | `python -m tools.runners.control_plane_probe --backend-url "$LANGBOT_BACKEND_URL"` | 仅依赖 `tools/base/`。 |
| 从 SQLite/PostgreSQL 只读检查 `RunLedger` | `tools.base.ledger.connect_readonly` + `high_water_mark` | 绝不修改 Core 数据库。 |
| 审核测试是否真正捕获关键模块缺陷 | `python -m tools.runners.mutation_audit --target <file.py> --test-cmd "pytest -q <test.py> -x" --output .qa/mutation` | 每变异体具有独立覆盖层；绝不修改工作树。用 `--only M005 --repeat 2` 重新验证特定缺口。 |
| 浏览器 / WebUI 验证 | `(cd skills && ./bin/lbs suite plan browser-smoke)` | 自动复用 `mock_llm` 及 `log_scan`。 |

## 2. 将新功能或子系统接入测试及 CI 作业

先使用[针对性测试映射](../../tests/README.md#find-a-focused-test-for-a-change)及 `python3 tools/ci_core_tests.py suggest --base origin/master` 查找受影响的检查。

| PR 变更内容 | 必需测试 | 必需 CI / 测试工具接入 |
| --- | --- | --- |
| 纯业务逻辑或辅助函数 | `tests/unit_tests/<domain>/` | 已由 `run-tests.yml` 覆盖（无须编辑工作流）。 |
| 持久化、存储、API 或迁移 | `tests/integration/<domain>/`（模式变化时加上迁移检查） | 检查 `tools/ci_core_tests.py` 与 `.github/actions/classify-test-changes/classify.py`，确保新路径触发正确集成/迁移通道。 |
| 新跨组件子系统（如 `workflow`、`scheduled tasks`、`box`、`runner`、新运行时桥接） | 位于 `tests/e2e/test_<feature>_e2e.py` 的真实进程 E2E 测试，复用 `tools/base/fake_llm.py`、`tools/base/env.py`、`tests/e2e/utils/config_factory.py` | 1. 在 `tools/ci_core_tests.py` 和 `.github/actions/classify-test-changes/classify.py` 注册包/测试路径。<br>2. 按下述四个 CI 不变式新增专用工作流 `.github/workflows/<feature>-e2e.yml` 或 `run-tests.yml` 中的作业。<br>3. 在 `tools/tests/test_ci_selection.py` 添加匹配的选择断言。 |
| 新公开 API、长时间流程或负载敏感路径 | `tools/cases/<domain>.py` 下领域用例 + `tools/contracts/regression_contracts.json` 中契约条目 | 接入 `tools/runners/ci_scenarios.py` / `tools/profiles/*.json`（由 `tools/profiles/profile.schema.json` 验证），若仅每日运行则接入 `.github/workflows/daily-endurance.yml`。 |
| 新 WebUI 流程或调试聊天交互 | `skills/skills/langbot-testing/` 下用例/测试集 | 运行 `(cd skills && ./bin/lbs index && ./bin/lbs validate)`。 |

### 任何新增工作流 / 作业需遵循的四项仓库 CI 不变式

任何涉及 Core/Runtime 的工作流均由 `tools/tests/test_ci_{workflows,telemetry,selection}.py` 自动检查：

1. **禁用遥测**：为服务作业设置 `SPACE__DISABLE_TELEMETRY: 'true'` 与 `ANONYMIZED_TELEMETRY: 'False'`。
   对 `docker/` 中的 Compose 作业，设置 `COMPOSE_FILE: docker-compose.yaml:compose.ci.yaml`，并参照 `test-dev-image.yaml` 在启动前检查渲染后的 Core 环境。仅设置 Runner 变量不会将其传入容器。
2. **验证 JUnit 报告**：将 `--junitxml=<path>` 传给 `pytest` 并使用 `python tools/verify_junit.py <path>` 验证（拒绝空结果或纯跳过运行）。
3. **扫描服务日志**：运行 `uv run --no-sync python -m tools.runners.log_scan --input <logs> --allowlist tools/log_scan_allowlist.yaml`，使无声 traceback/5xx 导致作业失败。
4. **保持 `tools/` 分层清晰**：若 E2E 测试导入 `tools/` 下的文件，将其加入 `.github/actions/classify-test-changes/classify.py` 中的 `E2E_TOOL_PATHS`，并确保 `tools/base -> capabilities -> cases -> runners` 严格向下依赖。

## 3. PR 前自检命令

```sh
# 1. Affected product tests
uv run pytest tests/unit_tests/<domain> -q
uv run pytest tests/integration/<domain> -q

# 2. If you touched tools/, workflows, or change-selection
uv run pytest tools/tests/test_ci_selection.py tools/tests/test_ci_workflows.py tools/tests/test_ci_telemetry.py -q
uv run pytest tools/tests -q

# 3. Static architecture & lint gates
python scripts/gates/check_module_graph.py
python scripts/gates/check_storage_boundaries.py --strict-baseline
python scripts/gates/check_tools_boundaries.py
uv run ruff check src/langbot/ tests/ tools/ --output-format=concise
uv run ruff format src tools --check

# 4. If you touched skills/
(cd skills && npm run check)
```
