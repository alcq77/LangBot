# 变异测试试点：`tools/capabilities/gate.py`

辅助测试质量试点（T14），审核 `tools/tests/test_regression_gate.py` 是否发现 `tools/capabilities/gate.py`（`supervise()`）中的真实行为回归。

## 范围与方法

- **目标模块**：`tools/capabilities/gate.py`（140 行）
- **测试命令**：`.venv/bin/pytest -c pytest.ini -o pythonpath= tools/tests/test_regression_gate.py -q --tb=line -x`
- **执行环境**：`ob-186`（`obrde.dev-ym11`）、Python 3.14.10、`pytest 9.0.3`、逐变异体隔离目录覆盖层、6 个并发 worker、每变异体 15 秒超时。
- **应用的 AST 算子**：比较翻转（`==`/`!=`/`<`/`<=`/`>`/`>=`/`in`/`not in`/`is`/`is not`）、布尔运算符（`and`/`or`）、算术（`+`/`-`）、布尔字面量（`True`/`False`）、整数边界偏移（`±1`）及 `if` 条件取反。
- **产品代码改动**：无（仅在 `tools/tests/test_regression_gate.py` 中增加测试）。

## 摘要

| 指标 | 之前 | 之后（+6 个测试） |
|---|---:|---:|
| 生成的唯一 AST 变异体 | 62 | 62 |
| 基线（`tools/tests/test_regression_gate.py`） | 11 项通过 | 17 项通过（2/2 独立运行） |
| 已杀死 | 35（56.5%） | 49（79.0%） |
| 存活（`VERIFIED_GAP` → 2/2 已杀死） | 14 | 0 |
| 存活（`NO_NEW_TEST_JUSTIFIED`） | 12 | 12 |
| 超时（`15s` 上限，单独报告） | 1（`M032`） | 1（`M032`） |
| 墙钟时间 | 52.1 秒（全部 62） | 54.5 秒（27 × 2 次独立运行） |

## 已验证行为缺口（`VERIFIED_GAP`，全部 2/2 已杀死）

| 行为缺口 | 已杀死变异体（2/2） | 契约 / 不变式依据 | 新增测试 |
|---|---|---|---|
| 创建嵌套私有（`0o700`）输出目录，并在现有目录上按失败即关闭原则拒绝 | `M014`、`M015`、`M017` | `supervise()` 绝不能混用已有输出目录中的过期证据，并创建私有（`0o700`）目录 | `test_gate_creates_private_nested_output_and_refuses_existing_directory` |
| 资源样本中相对的 `elapsed_seconds`，PID 采样失败时峰值为 `0` | `M046`、`M057`、`M058` | 采样时间戳相对运行起点（`0 <= elapsed <= total`），失败的 PID 快照默认峰值为 `0` | `test_gate_samples_record_relative_elapsed_and_zero_peaks_on_missing_pid` |
| 进程在记录任何样本前退出时资源峰值为 `0` | `M053`、`M054` | 空采样流仍须对 `rss_bytes`、`threads` 和 `open_fds` 报告 `0` | `test_gate_records_zero_resource_peaks_when_process_exits_without_samples` |
| 非 `SIGKILL`/`SIGTERM`/`SIGINT` 的信号分类，包括 `-1`（`SIGHUP`） | `M050`、`M055` | 特殊处理信号之外的负返回码分类为 `signal_<signum>` | `test_gate_classifies_sighup_as_signal_1` |
| 追踪索引期间容忍损坏的 `actions.jsonl`（`allow_corrupt=True`） | `M030` | `actions.jsonl` 中写入途中截断的行必须计为 `corrupt_lines`，而非导致门禁结束处理崩溃 | `test_gate_indexes_corrupt_actions_file_without_failing` |
| 自定义名称的 `*.inflight.jsonl` 发现，包括有无恢复操作的情况 | `M005`、`M028`、`M029` | 第一次发现循环必须注册非 `actions.jsonl` 文件，不论是恢复操作时，还是已有刷新完成的 `.jsonl` 对应空 `.inflight.jsonl` 时 | `test_gate_registers_custom_named_inflight_journals_with_and_without_recovery` |

## 剩余变异体（`NO_NEW_TEST_JUSTIFIED` 与 `TIMEOUT`）

| 变异体 | 行 | 状态 | 理由 |
|---|---:|---|---|
| `M032` | L28 | `TIMEOUT`（2/2，15.0 秒） | `budget - (now - started)` → `budget + (now - started)` 使剩余预算单调增长，导致超时测试挂起至测试工具的 15 秒上限。单独记录为 `TIMEOUT`，不计为断言杀死。 |
| `M012` | L108 | `SURVIVED`（`NO_NEW_TEST_JUSTIFIED`） | `rglob("*.inflight.jsonl")` 产生不同路径，因此首次访问时 `actions_path not in seen_action_paths` 始终为 `True`；除非两个 inflight 文件映射到同一主文件名，将 `and` 变为 `or` 的行为等价。 |
| `M023`、`M033` | L69, L29 | `SURVIVED`（`NO_NEW_TEST_JUSTIFIED`） | 真实墙钟运行中，若不使用脆弱时钟模拟，`time.monotonic()` 上精确浮点相等（`<=` 对 `<`）不可达。 |
| `M035`、`M043`、`M047`、`M059`–`M062` | L29, L53, L55 | `SURVIVED`（`NO_NEW_TEST_JUSTIFIED`） | 内部轮询节奏 / `process.wait` 超时限制（`0..1s`）；固定精确休眠间隔会过度规定未承诺的实现细节。 |
| `M048`、`M049` | L88 | `SURVIVED`（`NO_NEW_TEST_JUSTIFIED`） | JSON 缩进宽度（`indent=2` → `1`/`3`）是美化打印格式，不是语义契约。 |

## 建议

- **不要将变异测试纳入阻塞 PR 的 CI**：即便单个 140 行模块以 6 个 worker 执行也需要约 52 秒，且等价/节奏变异体需要人工或 Agent 分诊。
- **按需使用 / 定期审核**高价值的门禁、权限及台账模块，因为无声误判通过的代价较高（如 `tools/base/log_scan.py`、`tools/base/ledger.py`、`tools/base/cleanup.py` 和核心持久化/授权不变式）。
