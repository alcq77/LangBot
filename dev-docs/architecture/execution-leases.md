# Host 执行租约

带租约的执行是 Host 启动的运行中 `agent_run`（`queue_name IS NULL`），或者
`pending` 状态的 `monitoring_messages` 记录。
该记录保存其 Host 进程（`execution_owner_id`，进程启动时选定的 UUID）和过期时间（`execution_lease_expires_at`）。
只要所有者存活，就会持续续期。一旦过期，任何 Host 都可将记录标记为中断：
运行变为 `failed`，错误为 `Execution interrupted: the LangBot host stopped renewing its lease.`；
消息变为 `error`，带有 `ExecutionInterrupted` 监控错误。
读取方仅在租约未过期时将 `pending` 消息视为活跃。

## 为何需要作用域注册表

LANG-326 之前，每次维护扫描所有活跃工作区绑定。
每个工作区需执行一次绑定校验及两个租户事务，依次进行。
云端（约 3,000 个工作区）每次扫描耗时约 140–150 秒，长于 120 秒租约。
因此超过约两分钟的执行都会被自身仍存活的 Host 回收。
之后其 `finalize_run` 因 `Cannot transition terminal run ... from failed to completed` 失败，
用户即使已经生成回复也只能看到“Request failed”。

## 设计

`execution_lease_scopes(owner_id, workspace_uuid, expires_at, generation)` 是没有行级安全的全局表，
只指定 Host 所有者及工作区。其记录表示“此所有者可能在该工作区持有带租约记录”。

- **注册。** `register_execution_scope()` 在写入带租约记录之前运行，使用独立短事务，
  因此进程崩溃不会遗留无作用域指向的带租约记录。它通过 upsert 增加 `generation`。
  同一轮（20 秒）内的重复注册由内存响应。
- **定时轮询**（每 20 秒；租约 120 秒）：
  1. 使用一次 `UPDATE` 为此所有者所有未过期作用域续期。
  2. 对该所有者的每个作用域（最多同时处理 4 个），按模型运行一个租户事务。
     该事务为所有者记录续期，回收工作区内已过期记录，并检查所有者是否仍有活跃记录。
     对没有活跃记录且上一租约周期无注册的作用域，只有在其 `generation` 未改变时才删除。
  3. 回收最多 50 个已过期作用域（属于死亡或停滞的 Host）。
     接触工作区之前检查其绑定；属于其他实例或处于隔离屏障时将作用域推迟 10 分钟；
     工作区不存在则移除作用域。仅在所有者不再持有该工作区的活跃记录后删除作用域。
- **成本。** 一次轮询的复杂度为 O（此 Host 在途执行所涉及工作区数 + 已过期作用域数），
  与工作区总数无关。轮询从不列出工作区绑定。单次轮询超出租约三分之一时长，循环记录警告。
- **绝不接管已过期租约。** 如果所有者租约失效（例如事件循环停滞），其记录可能已被回收。
  该所有者稍后结束运行时，`finalize_run` 可将自身 `failed`/中断状态替换为实际结果。
  仅当 `execution_owner_id` 指向当前进程时适用。其他 Host 永远不可复活已结束运行。
- **升级。** 迁移 `0046_execution_lease_scopes` 为已经带租约的记录回填作用域，
  因而此前进程遗留的孤立执行仍可回收。

测试：`tests/unit_tests/test_execution_lease_scopes.py`（SQLite）
及 `tests/integration/persistence/test_execution_lease_scopes_postgres.py`。
