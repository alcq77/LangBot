# LangBot 质量工具

使用这些工具运行后端回归、检查已有运行的证据，或评估模型支持的流水线。
在项目 Python 环境已激活时，从仓库根目录运行命令。

对单一行为，从[针对性 pytest 示例](../tests/README.md#find-a-focused-test-for-a-change) 开始。
`mock_llm` fixture 使用与 `tools.runners.mock_llm` 相同的 HTTP 服务和场景格式。客户端运行于 pytest 之外时使用 CLI。

## 代码与测试位置

测试工具包含三个可复用层。依赖从 cases 指向 capabilities，再指向 base。
[Runners（运行器）](runners/) 调用这些层执行测试集或暴露独立工具。

| 层 | 用途 |
| --- | --- |
| [`tools/base`](base/) | 共享 HTTP、环境、日志、模拟模型及只读台账辅助工具 |
| [`tools/capabilities`](capabilities/) | 工作负载生成、测量、基准求值器及证据报告 |
| [`tools/cases`](cases/) | 产品专属刺激及预期结果 |

[Profiles（配置档）](profiles/)、[fixtures（测试数据）](fixtures/)及 [contracts（契约）](contracts/) 提供输入并定义测试工具覆盖的行为。
[`tools/evaluation`](evaluation/README.md) 负责公开数据集评估。[`scripts/gates`](../scripts/gates/) 存放静态仓库检查。
产品测试位于 [`tests/`](../tests/README.md)。Agent 及浏览器 QA 使用 [`skills/` 中的 `lbs`](../skills/README.md)。

## 运行独立工具

确定性 LocalAgent 重放、交付故障、并发取消及每日耐久比较，参见[Agent 回归检查](docs/agent-regressions.md)。

启动确定性 OpenAI 兼容测试后端。
如 Core 在同一主机运行，在 LangBot 中将服务商指向 `http://127.0.0.1:18080/v1`，否则使用 Core 容器可达的主机地址。
使用仅供测试的 API 密钥，并选择 `mock-chat` 进行基础生成检查。[模拟模型与故障注入](docs/mock-backends.md)

```sh
python -m tools.runners.mock_llm --port 18080 --record /tmp/langbot-mock-requests.jsonl
```

使用允许名单扫描已保存日志，或针对延迟预算检查公开健康及系统信息端点。
添加 `--strict` 使日志扫描在发现允许名单之外的情况时失败。

```sh
python -m tools.runners.log_scan --input /path/to/core.log \
  --allowlist tools/log_scan_allowlist.yaml --output .qa/log-scan
python -m tools.runners.control_plane_probe --backend-url "$LANGBOT_BACKEND_URL"
python -m tools.runners.mutation_audit --target tools/capabilities/gate.py \
  --test-cmd "pytest -q tools/tests/test_regression_gate.py -x" --output .qa/mutation-gate
```

使用 Python 中的 base 辅助工具。下述示例验证 SQLite 队列选项，并从现有 Core 数据库读取最高台账行 ID。连接以只读方式打开。

```sh
python - <<'PY'
from contextlib import closing
from pathlib import Path

from tools.base.env import ledger_reference, validate_database_options
from tools.base.ledger import connect_readonly, high_water_mark

validate_database_options(database_url=None, sqlite_queue='on')
database = ledger_reference(None, Path('/path/to/core.db'))
with closing(connect_readonly(database)) as connection:
    print(high_water_mark(connection))
PY
```

<a id="run-one-regression-case"></a>

## 运行一个回归用例

在 Linux 上准备服务前，列出启用用例、契约 ID 与资源依赖。
基础用例使用 `--suite smoke`，扩展覆盖使用 `--suite scenarios`。
仅执行命令需要 Docker、已安装的 `lbctl` 及插件依赖。

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite smoke --list-cases
uv run --no-sync python -m tools.runners.regression_ci --suite smoke --case fallback429 \
  --plugins plugins --lbctl /path/to/lbctl --output .qa/fallback429
uv run --no-sync python -m tools.runners.regression_report diagnose .qa/fallback429
```

针对断连，在列表和运行命令中均使用 `--suite scenarios --scenario-groups faults`，并在运行命令附加 `--case model.stream_disconnect`。
对于不可单独选择的用例，遵循其 `reason` 运行整个分组。
共享的组轮次、检索控制及清理仍保持启用。单用例报告不能通过完整测试集门禁。

诊断命令读取本地证据，打印 JSON，在失败、证据缺失或环境受阻时以非零退出。
检查 `first_failure`、`errors`、`evidence` 及 `reproduce`。审核命令并使用新输出目录。
如果适用，通过 `LANGBOT_REGRESSION_DATABASE_URL` 提供同一个一次性 PostgreSQL 数据库。
重放使用当前检出版本及已安装依赖。

独立 pytest 模块可以并发运行。全栈 Docker 回归在机器上按 Linux 账户预留一个槽位，并保留专用守护进程检查。
忙碌时排队或使用独立 runner。绝不要移除另一轮运行的容器。

## 选择工作负载

源码栈运行使用安装了项目依赖的一次性 Linux 环境。
用本地输入替换占位路径，并为每轮运行指定新输出目录。
源码栈运行使用提供的 `lbctl`、本地插件源码和默认 Docker。[源码栈设置及证据](docs/regression.md#pr-smoke-gate)

执行评估前准备问题计划、流水线配置档及 API 密钥。
VDB 启动器需要本地插件 wheelhouse 及检出目录外的输出目录。
[评估设置](evaluation/README.md) · [VDB 设置](docs/vdb-benchmark-public.md#setup-and-run)

| 测试类型 | 示例命令 |
| --- | --- |
| 功能冒烟 | `python -m tools.runners.regression_ci --suite smoke --lbctl /path/to/lbctl --plugins plugins --output .qa/smoke` |
| Core、Runtime 及 Box 跨组件集成 | `python -m tools.runners.regression_ci --suite isolation --lbctl /path/to/lbctl --plugins plugins --output .qa/isolation` |
| 负载 / 混合负载 | `python -m tools.runners.regression_ci --suite endurance --mixload-profile tools/profiles/mixload-smoke.json --lbctl /path/to/lbctl --plugins plugins --output .qa/mixload` |
| 带种子模糊测试 | `python -m tools.runners.regression_ci --suite fuzz --fuzz-seed 20261201 --lbctl /path/to/lbctl --plugins plugins --output .qa/fuzz` |
| 浸泡测试 | `python -m tools.runners.regression_ci --suite endurance --load-profile tools/profiles/arrival-soak.json --budget-seconds 1200 --lbctl /path/to/lbctl --plugins plugins --output .qa/soak` |
| 公开数据集评估 | `python -m tools.evaluation.pipeline --plan /path/to/plan.json --profile /path/to/profile.json --output .qa/evaluation --api-key-env LANGBOT_API_KEY` |
| 向量数据库基准 | `python -m tools.runners.vdb_benchmark_local --suite scifact --profile tools/profiles/vdb-public-scifact-smoke.json --plugin-wheelhouse /path/to/wheels --output /tmp/langbot-scifact` |
| 按需变异审核 | `python -m tools.runners.mutation_audit --target <module.py> --test-cmd "pytest -q <test.py> -x" --output .qa/mutation` |

[跨组件验收指南](../dev-docs/CROSS_COMPONENT_TESTING.md) 将产品变更映射至必需测试集，并解释 CI 分层。

## 检查工具变更

使用 pytest 或 CI 使用的 unittest 发现命令运行工具测试集，再运行边界门禁。

```sh
pytest tools/tests
python -m unittest discover -s tools/tests -p 'test_*.py'  # same suite
python scripts/gates/check_tools_boundaries.py
```

部分工具测试启动本地 HTTP 服务器，要求回环套接字。普通 `pytest` 会发现在 `tests/` 下的产品测试。

## 指南

- [开发者与 Agent 指南：使用 QA 工具及接入 CI 作业](docs/adding-tests-and-jobs.md)

- [回归测试集配置档、诊断及 CI 负载运行手册](docs/regression.md)
- [可配置混合负载](docs/mixload.md)
- [模拟后端与故障注入](docs/mock-backends.md)
- [已发布插件准备与重放](docs/published-plugins.md)
- [公开 VDB 检索基准](docs/vdb-benchmark-public.md)
- [VDB 上传及 RAG 内存基准](docs/vdb-benchmark-memory.md)
- [公开数据集评估流程](evaluation/README.md)
- [变异测试试点（`gate.py`）](docs/mutation-pilot-gate.md)
