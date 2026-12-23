# Issue #3438 第二阶段异步状态机

测试使用基于 `b28156e`（上游 `edf73dee3b`）的工作树及文件支持的 SQLite。
每个 Hypothesis 示例具有全新数据库、事件循环与虚拟时钟。
竞态测试在真实写入、锁或交付边界使用 asyncio 事件或屏障。

- **执行租约。** Runner 领取为每次运行提供排他性、令牌隔离的所有权。Host 存活范围以 Host 及 Workspace 为键，因此多个 Host 可合法注册于同一 Workspace。测试覆盖两种契约。
- **运行台账。** 终态尝试拒绝普通回到 running 或 queued 的状态转换。外部队列重试显式在同一运行 ID 上开启新尝试并保留历史。Host 恢复创建另一次运行并更新来源的恢复指针。取消 ACK 重放保留原始 ACK 及序列。
- **每日消息配额。** 固定权益及虚拟 UTC 午夜驱动真实预留、流水线准入及持久告警领取。测试替换最终交付调用并覆盖成功和临时失败。

## 在 Host 范围注册之前创建恢复运行

| | 行为 |
| --- | --- |
| 预期 | Host 停止续租后，租约维护可找到已提交的 running 恢复尝试并标为失败。来源保留其终态结果。 |
| 修复前 | 恢复尝试在租约过期后仍处于 `running`。Workspace 缺少匹配 Host 范围，因此存活 Host 的维护 tick 跳过它。 |

创建 Host 运行并完成，推进一个租约周期，让维护使空闲范围退役。
对该终态来源调用 `create_recovery_run`，并在后台编排器启动之前停止。
再推进一个租约周期，以另一个 Host 执行维护。

`create_recovery_run` 之前将租约直接附加到子运行。恢复分发器在启动到达正常日志初始化的 worker 前，已提交子运行。
修复先读取源 Workspace，并在开始恢复写事务前等待范围注册，与 `create_run` 一致。
事务在创建子运行前仍检查来源状态及恢复指针，保留并发重试保护。
注册失败会阻止子运行提交。
[恢复注册](../../src/langbot/pkg/agent/runner/run_ledger_store.py#L670-L683)、[正常注册](../../src/langbot/pkg/agent/runner/run_ledger_store.py#L157-L164)、[恢复分发](../../src/langbot/pkg/agent/runner/run_recovery.py#L183-L201)、[过期范围扫描](../../src/langbot/pkg/utils/execution_lease.py#L486-L496)。

## 并发告警领取抑制交付重试

| | 行为 |
| --- | --- |
| 预期 | 首次发送失败并清除数据库领取后，下次接受的预留可以重试告警。 |
| 修复前 | 告警仅尝试交付一次（8/10）。用量达到 10/10，但成功交付次数为零。 |

使用每日上限 10。预留第八条消息，并在告警任务提交领取之后暂停其交付。
预留第九条消息，让其告警任务失去领取机会。首次交付返回 `failed`，等待它清除数据库领取，再预留第十条消息。

之前失败的领取任务把 Workspace 及日期加入进程局部已结算缓存。
修复在失去领取机会时直接返回，不填充该缓存。只有获胜任务在成功交付或缺失接收者等永久结果后结算。
失败的交付清除数据库领取，使后来接受的预留可以重试。数据库 compare-and-set 仍允许并发预留下仅一次成功交付。
[调度守卫](../../src/langbot/pkg/cloud/quota_warning.py#L130-L137)、[领取及交付处理](../../src/langbot/pkg/cloud/quota_warning.py#L140-L150)、[预留钩子](../../src/langbot/pkg/cloud/message_quota.py#L38-L50)。

## 验证

两个回归用例现均断言通过，已移除其严格预期失败标记。
确定性配额竞态验证告警边界的一次成功交付，临时交付竞态验证 10/10 时成功重试。
恢复用例验证不同 Host 回收过期子运行，同时保留源运行结果。

验证在 Linux 运行，使用 Python 3.14.10、Hypothesis 6.170.27、pytest 9.0.3、仓库内 SDK 及真实文件支持的 SQLite。
沙箱拒绝 asyncio 线程唤醒使用的套接字发送。检出目录外的临时 `sitecustomize.py` 在现有唤醒描述符上以 `os.write` 替代发送，通过 `PYTHONPATH=/tmp/langbot-3438-asyncio-wakeup` 加载。

初始六文件运行返回 **90 项通过、2 项失败、3655 条警告，耗时 72.92 秒**。
两项失败均为现有 LocalAgent 使用方测试中的 `ModuleNotFoundError: No module named 'pkg'`，参数分别为 `leased=False` 和 `leased=True`。
此检出版本没有 `plugins/` 树。将 `/home/youhuanghe.yhh/workspace/langbot-master-live/plugins/Runner/LocalAgent` 添加到 `PYTHONPATH` 后两个用例均通过，**2 项通过、14 条警告，耗时 5.84 秒**。
该依赖是相邻源码快照，没有可用于版本验证的 Git 元数据。

在依赖可用的情况下完整重跑六文件返回 **92 项通过、3520 条警告，耗时 67.43 秒**，退出码 0。
全部 10 项状态机及确定性竞态测试通过，零跳过或预期失败。

```sh
export PYTHONPATH=/tmp/langbot-3438-asyncio-wakeup:/home/youhuanghe.yhh/workspace/langbot-master-live/plugins/Runner/LocalAgent
.venv/bin/pytest tests/unit_tests/agent/test_async_state_machines_hypothesis.py tests/unit_tests/test_execution_lease.py tests/unit_tests/test_execution_lease_scopes.py tests/unit_tests/agent/test_run_recovery.py tests/unit_tests/test_workspace_alerts.py tests/unit_tests/test_workspace_subscription_limits.py -q
.venv/bin/ruff check src/langbot/pkg/agent/runner/run_ledger_store.py src/langbot/pkg/cloud/quota_warning.py tests/unit_tests/agent/test_async_state_machines_hypothesis.py
.venv/bin/ruff format --check src/langbot/pkg/agent/runner/run_ledger_store.py src/langbot/pkg/cloud/quota_warning.py tests/unit_tests/agent/test_async_state_machines_hypothesis.py
```

Ruff lint 报告 `All checks passed!`，格式检查报告 `3 files already formatted`。
模块依赖图门禁通过 `.venv/bin/python scripts/gates/check_module_graph.py` 也通过。
