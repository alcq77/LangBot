# Agent 回归检查

在更改 runner、分派、权限或事件存储之前使用这些检查。
测试套件使用合成输入和本地服务，不将模型 Provider 账户纳入比较。

## 重放固定会话

在两个 LocalAgent 目录中使用相同 Python 和 SDK 运行同一个
[行为测试](../../plugins/Runner/LocalAgent/tests/test_behavior_replay.py)及其 Host 夹具。
使用两个独立检出版本。若较早的可丢弃检出版本早于此测试，则将测试模块复制至该版本。
解读差异之前，检查两个版本均支持夹具。

```sh
(cd "$BASE/plugins/Runner/LocalAgent" && "$PYTHON" -m tests.test_behavior_replay --record "$RESULTS/base.json")
(cd "$CANDIDATE/plugins/Runner/LocalAgent" && "$PYTHON" -m tests.test_behavior_replay --record "$RESULTS/new.json" --compare "$RESULTS/base.json")
```

每次运行独立检查流式和非流式历史压缩、有序工具调用、后续消息确认、
空后续消息以及投递前取消的预期行为。
记录捕获模型输入、工具参数、输出事件及用量。
历史预期失败即使比较两个完全相同的记录也仍然是失败。
此夹具覆盖插件接口。插件迁移前的进程内 runner 需要独立适配器且不支持所有场景。

## 检查投递与撤销

在指定环境中从仓库根目录运行。

```sh
(cd sdk && uv run python -m pytest tests/runtime/io/test_rpc_delivery.py)
uv run python -m pytest tests/integration/plugin/test_artifact_live_bridge.py -k concurrent_revocation
```

SDK 测试在内存链路上的两个真实处理函数之间注入故障。
无论是写入丢弃还是仅回复丢弃，未完成的请求都会失去连接。
调用方无法根据断开连接推断结果。
重连后独立读取账本可区分两种情况并检查重连未重复写入。
测试覆盖进行中的去重。使用新请求 ID 的应用重试具有独立语义。

Core 测试在制品服务处暂停四个已准入的写入，在共享 SQLite 的第二个副本上撤销安装授权，
并检查记录、字节和清理。还覆盖其他安装及另一 Workspace 中的相同插件。
关卡位于服务的最终权限检查之前。不能回滚已提交的写入。

Runner 和 SDK CI 也运行三种固定变异，各自在临时副本中执行。
手动运行时使用相应项目的测试解释器。

```sh
(cd plugins/Runner/LocalAgent && uv run --extra dev python ../../../scripts/gates/check_agent_mutations.py delivery steering)
(cd sdk && uv run python ../scripts/gates/check_agent_mutations.py duplicate)
```

两种选定模式都必须通过，在故障存在时因断言而失败，且恢复后再次通过。
锚点缺失、跳过、超时、导入错误或存活变异体均使检查失败。
重构受保护条件时更新锚点并证明相同的失败。
更广泛的探索性运行请使用[变异审计](mutation-pilot-gate.md)。

## 取消活动工具

标准 `isolation` 套件在另一会话活跃时取消一个调试流。
对于本地 Docker 守护进程及 PostgreSQL 测试数据库，
在私有 QA 环境中使用此额外负载配置。

```sh
LANGBOT_QA_CANCEL_PRESSURE=1 python -m tools.runners.regression_ci \
  --suite isolation --database-url "$TEST_POSTGRES_URL" \
  --lbctl "$LBCTL_BIN" --plugins plugins --output .qa/isolation-pressure
```

关闭流之前，测试观测到一个运行中的工具及 19 个活跃邻近 Run。
它在关闭时间戳再次检查其持久化时间区间，并验证每个回复、模型请求及终态。
原始容器 ID 和 exec ID 必须显示在延迟标记命令能够完成之前已非成功退出。
普通套件还检查替换及截止时间后的标记。
缺少 Docker 事件或重叠不足使实验失败。
此测试假定测试工具和 Docker 守护进程共享时钟。无法检测任意外部副作用。

在 `gate/suite/cases.json` 中，`close_to_terminal_ms` 测量存储的终态时间戳。
`cancel_observed_ms` 包含轮询和独立验证。
`old_box.close_to_box_stop_ms` 测量关闭后原始容器的存活时长。
这是一次真实取消。混合负载中的取消轮询次数不衡量停止活动工具的时间。

## 比较每日耐久运行

每个混合请求必须在 HTTP、模拟模型、所属 Run 及其有序事件流之间对账一致。
成功轮次恰有一条已完成消息和一个终态事件。
脚本化 Box 轮次还要求两个有序、配对的命令。
允许终态后的 Host 审计记录。断开的调试流也可由 Host 以已取消状态终结。

```sh
python -m tools.runners.endurance_baseline "$BASE_RUN" "$NEW_RUN" \
  --backend postgresql --profile tools/profiles/nightly-pressure.json --output comparison.json
```

对于 SQLite 通道指定 `sqlite`。
每个输入是包含 `gate/` 和 `plugins/` 的运行根目录，或下载的通道制品。
比较相同且未启用跟踪的配置。
对短本地运行，将实际配置 JSON 同时提供给负载生成器及比较器。

定时及扩展的未启用跟踪的 Daily 任务将每个阶段与默认分支上最近一个有资格的较早定时 Daily 比较。
成功运行具有资格。如果运行在其他位置失败，则两项混合任务及合并覆盖率和性能任务必须成功。
早于该关卡的运行改为需要原始覆盖率仪表板任务。
失败或不完整的比较不能推进滚动参考。

工作流按数据库选择制品，包括部分重跑。
托管比较忽略临时主机名，要求相同架构及 CPU 数量。
缺少证据、业务关卡失败、工作负载改变，或每个场景和阶段成功数少于 30，
均使判定为 `INCOMPLETE` 并导致任务失败。

| 指标 | 回归阈值 |
| --- | --- |
| 已发送/计划量、包含排空的成功 RPS | 降低超过 10% |
| 至少 900 秒持续阶段后半段的分派速率 | 降低超过 10% |
| 每场景 HTTP P95 | 增加超过 20% |
| Core、Runtime 和 Box 峰值 RSS 及冷却末尾 RSS 中位数 | 增加超过 10% |
| 持续阶段每成功请求的 Core GC 毫秒数 | 增加超过 15% |

即使相对比较通过，未达到目标 RPS 时报告也会警告。
短阶段 GC 变化单独报告，因为一次回收可能跨越阶段边界。
无任何进程 GC 计数器的旧基线产生警告。
候选计数器缺失或重置使比较失效。

滚动比较可能遗漏逐步退化。
如需冻结参考或改变工作负载，将仓库变量 `DAILY_PERFORMANCE_BASELINE_RUN_ID`
设为默认分支上较早完成且两个数据库混合证据均通过的定时 Daily。
这会覆盖滚动选择。该运行必须仍位于最近 50 次已完成定时运行之中，
且制品未到期。成功比较后清除固定设置，恢复滚动基线。

### 观察期 Docker Box RSS 比较

SQLite 和 PostgreSQL 上的定时及扩展未启用跟踪的混合运行并行记录两项测量。
已有三秒进程树峰值及冷却检查仍决定任务和基线资格。
峰值检查失败仍阻止提升。Core、Runtime、容器检查及负载生成保持不变。

第二项测量每秒仅从 Linux procfs 读取一次 Box 进程树。
每个阶段在 `resources.jsonl` 旁存储 `box-rss.jsonl`。
若要本地采集，在 Docker Endurance 运行中设置 `LANGBOT_QA_BOX_RSS_SHADOW=true`。
使用上述同一命令比较两份制品。
任务摘要及各数据库报告的 `box_rss_shadow` 部分显示拟议规则会如何判定。

- 负载期间（包括排空）比较连续 30 个每秒样本的最大均值。
  每次向前移动一个样本的窗口。复用已有冷却最后 30 秒中位数。
- 持续 RSS 或冷却 RSS 任意一项上升超过 10% 判为 `REGRESSION`。
  若仅任一采样频率的原始峰值上升超过 10%，结果为 `WARN`。
  检查记录的峰值时间、进程数和根 RSS，以区分更大的 Box 进程与重叠 CLI 子进程。
- `NO_BASELINE` 表示参考缺少一秒采样证据。
  保留候选测量供下一次比较。候选数据缺失、间隙、非法时间戳、进程标识改变
  或不兼容的主比较均判为 `INCOMPLETE`。绝不以旧三秒样本替代。

即使插件或工作负载变更阻止比较，混合任务的观察表仍显示当前峰值和最高 30 秒均值。
额外判定为建议性质。切换关卡前审查两个数据库的判定分歧。
调查仅影子测量的变化期间，使用显式固定设置保持已知参考。
