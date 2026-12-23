# Box 子系统 TLA+ 形式化模型

四个小型模型 TLC 规约，用于验证 LangBot Box 的并发、生命周期、容量与计费不变量：

| 模型 | 覆盖协议 | 安全性不变量 | 活性属性 |
|---|---|---|---|
| `BoxGenerationFence.tla` | 共享 `reuse_key` 的同组实例超时退役和条件恢复（`P1-4`） | `NoPermanentFailure`、`NoExecOnClosedRun`（ExternalDelete 仍受隔离屏障保护） | `NoStuckStale` |
| `BoxManagedHold.tla` | `ManagedBoxTurn` 带屏蔽保护的获取操作与并发 `finish()`（`P1-3`、`P1-D`） | `NoLeakedHoldAfterFinish` | `EventuallyClosedNoLeak` |
| `BoxSessionCapacity.tla` | 启动失败的探测/回收和按实例代次限定的租约（`P1-5a`） | `SlotInBounds`、`NoPrematureReuse`、`NoLeaseBleed` | `CapacityEventuallyReclaimed` |
| `BoxE2BRecovery.tla` | 正常删除的 `kill_confirmed` 与 `PAUSE_UNKNOWN` 计费对账（`P1-B`、`P1-C`） | `NoSilentBillingGap`、`NoFalseDeletedVM` | `EventuallyReclaimed` |

每个模型包含三份配置：
- `*_buggy.cfg`：修复前的协议（预期发现反例）
- `*_unsafe_mutant.cfg`：移除安全保护的变异版本，用于防止虚假通过（预期发现反例）
- `*_fixed.cfg`：修复后的协议（必须以 0 个错误完成）

运行全部 12 项检查：

```bash
./dev-docs/formal/box/run_tlc.sh
```
