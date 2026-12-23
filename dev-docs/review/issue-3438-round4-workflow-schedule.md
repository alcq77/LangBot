# Issue 3438 第 4A 轮：工作流执行与调度

两个测试集覆盖 13 个 pytest 用例。验证工作流遍历器、持久化运行与表状态、本地日历计算，以及使用 SQLite 的竞争调度 worker。本轮工作复现了四项缺陷。

| 边界 | 反例 | 修复与回归 |
| --- | --- | --- |
| 工作流取消 | 手动运行等待某步骤期间取消。任务抛出 `CancelledError`，但 SQLite 执行状态仍为 `running`，且无完成时间。 | 服务先记录终态失败及完成时间，再传播取消。另一个 Workspace 的并发运行独立完成或报告其转换错误。两项任务均结束，调用者只能读取自己的运行。 |
| 工作流重试预算 | 带 `retry=-1` 的历史步骤尝试零次。遍历器可能复用上一步输出并报告成功。 | 将重试限制在 0–3 次，始终执行首次尝试。测试注入步骤错误，检查停止与继续两种情况下的确切轨迹及错误。 |
| Cron 星期范围 | 星期字段的 `1-7` 是有效递增范围。展开之前将 7 归一化为星期日 0 会导致递增范围错误。 | 先展开数字范围，再归一化星期日。以星期日结尾的生成范围与 Python ISO 星期基准的八个连续日期比较。 |
| 调度负载下的取消 | 两个已领取的运行共享一个执行槽位。在仓库内暂停任务并取消排队运行后，第一个运行释放槽位时，排队运行仍可执行操作。 | 操作进入槽位等待前注册为可取消。超时仍从准入开始计时，worker 持有槽位直至完成。回归测试取消正在执行或排队的运行，并检查存活的交付 ID。 |

## 覆盖范围

- [工作流测试集](../../tests/unit_tests/workflow/test_workflow_execution_hypothesis.py) 生成包含汇合的分支图，包括 32 次连续决策。检查确切路径、在任何步骤执行前拒绝环、自环及缺失端点，并检查畸形、未知及单次解析的字面量引用。循环基准围绕预期轨迹长度改变请求迭代次数、迭代上限及步骤预算，包括 501 项请求。现有嵌套循环测试还覆盖生产的 1,000 步上限。
- 工作流持久化测试通过独立 Workspace 上下文检查已取消及存活的执行行。第二个模型将真实或模拟表变更逐一与内存行映射比较，并从另一 Workspace 尝试相同操作。
- [调度测试集](../../tests/unit_tests/schedule/test_schedule_state_machine_hypothesis.py) 使用四个时区的本地墙钟时间检查月末、闰日及跨越 UTC 日期。一次性提醒在其确切时刻过期。Cron 调度推进到包含该日期的下一年。生成的无效 Cron 字段必须抛出验证错误。
- 两至四个引擎共享基于文件的 SQLite 调度仓库。准入屏障保持已分发记录，同时生成序列暂停或恢复调度、删除调度或取消提醒。释放过期记录并再次 tick 后，测试检查执行器调用及持久化运行。独立屏障测试显式取消已领取运行。暂停防止后续领取；存活的已领取运行仍可完成。
- 提醒 API 使用[应用操作](../../src/langbot/pkg/api/application/reminders.py)及 [ReminderService](../../src/langbot/pkg/api/http/service/schedule_reminder.py)。所提议的控制器路径在本检出版本中不存在。实时 HTTP、PostgreSQL 及多进程交付不在这些单元测试范围。

## 验证

在 Linux 上测试基于 `f3493b3a057b26475a36476b8a5d7fb41286be57` 的工作树，使用 Python 3.14.10、Hypothesis 6.170.27 及仓库内 `sdk/src/langbot_plugin` 0.7.33。
沙箱拒绝 asyncio 本地套接字对发送。对于 pytest，已有临时适配器使用非阻塞管道实现来自 worker 线程（包括 aiosqlite）的事件循环唤醒。

```bash
export PYTHONPATH=/tmp/langbot-r3a-wakeup
.venv/bin/pytest -q tests/unit_tests/workflow/test_workflow_execution_hypothesis.py \
  tests/unit_tests/schedule/test_schedule_state_machine_hypothesis.py
.venv/bin/pytest -q tests/unit_tests/workflow tests/unit_tests/schedule \
  tests/unit_tests/persistence/test_schedule_repository.py tests/unit_tests/platform/test_workflow_routing.py \
  tests/unit_tests/telemetry/test_workflow_assistant_usage.py tests/unit_tests/telemetry/test_workflow_chain.py
```

针对性运行完成，**13 项通过、1537 条警告，耗时 29.24 秒**。
包含这些用例的相关运行完成，**430 项通过、3906 条警告，耗时 70.25 秒（0:01:10）**。
两项运行均无跳过或 xfail。所有六个涉及的 Python 文件均通过 `.venv/bin/ruff check` 与 `.venv/bin/ruff format --check`。模块依赖图门禁也通过。
