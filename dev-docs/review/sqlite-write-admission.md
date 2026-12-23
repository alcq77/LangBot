# SQLite 写准入实验

新建配置及省略键的默认值为 `database.sqlite.experimental_write_queue: split`。遵循现有显式值。修改后重启 Core。
所有模式均保留 WAL、30 秒 SQLite busy timeout 及 #3075 的短 Artifact 发布事务。

每个 SQLite 引擎拥有自身队列。
在 `split` 模式下，消息状态更新使用一个槽位；Artifact 发布、全部其他监控写入及 RunLedgerStore 写入共享另一槽位。
Ledger 事务准备或清理时，短状态更新可开始。
SQLite 仍将数据库写入串行化。每个任务在打开会话前取得槽位，并在会话退出后释放。

纯 Ledger 读取直接进入池。嵌套 Workspace 调用加入所属事务。
准入外的已有事务无法在中途安全获取槽位。
同一任务在持有任一槽位时尝试独立写入，会显式失败。其他引擎、其他进程及直接 SQL 不在队列范围。

## 复现

在具备 Core 测试依赖的开发主机上，为每个进程使用测试磁盘上的全新目录：

```sh
out=$(mktemp -d /path/on/test/disk/queue.XXXXXX)
for trial in off-1 on-2 on-3 off-4; do
    ADMISSION=${trial%-*} BENCH_OUT="$out/$trial.jsonl" PYTHONPATH=src:sdk/src:. \
        python -m pytest -q tests/manual/sqlite_write_admission.py -k sqlite-database \
        --basetemp="$out/tmp-$trial" || break
done
```

每个进程使用生产 SQLite 管理器初始化全新磁盘数据库。
每轮同时启动 4 个 Box 发布者（分别有 1、1、10、10 个已导出文件）、12 个写者（各向不同运行追加 4 个事件）及 4 个读取者（各查询某次运行 6 次）。
worker 共享一个引擎和池。以轮次索引为种子打乱启动顺序。
设置及文件导出先于计时。全部 76 项操作结束时停止计时。
校验所有发布及读取，并在每个进程结束时协调全部已持久化事件序列。

第 0 轮为预热，舍弃。按模式汇总各进程后续 16 轮。
百分位数使用最近秩。吞吐量为已完成发布、追加及读取的数量除以计时轮次时长之和。
首次写入时间从 Ledger 调用开始，在首次 INSERT 成功后立即结束；包含排队、连接获取、重复查找及驱动时间。
排队运行还测量锁获取内的耗时。两者均不单独分离 SQLite 内部锁等待。

## Linux 上 Artifact 与 Ledger 基准测试（监控加入队列之前）

两个设置的基线均为 #3075（`85b7c9107`）。Python 3.12.14、SQLite 3.53.1、ext4、数据库内容后端、单进程单引擎。
每个设置完成 1,536 次计时追加、128 次发布、768 次读取，没有缺失或重复事件序列。下列数据合并每个设置的两个进程。

| 指标 | 关闭队列 | 开启队列 |
| --- | ---: | ---: |
| Ledger 追加 P50 | 14.05 毫秒 | 44.69 毫秒 |
| Ledger 追加 P99 | 679.70 毫秒 | 433.57 毫秒 |
| 最慢 Ledger 追加 | 1,006.77 毫秒 | 532.66 毫秒 |
| 首次成功 Ledger INSERT 的最长时间 | 1,004.39 毫秒 | 530.22 毫秒 |
| 最长应用队列等待 | 无队列 | 526.77 毫秒 |
| 每秒全部完成操作数 | 111.26 | 164.92 |
| 读取 P50 | 21.60 毫秒 | 7.80 毫秒 |
| 读取 P99 | 256.73 毫秒 | 15.65 毫秒 |

两次开启队列试验的吞吐量均高于任一关闭队列试验，且读取及 Ledger P99 均较低。
原本快速追加的额外等待提高了中位数。本测量针对单引擎上的重叠突发；持续开环负载、监控写入及多进程竞争尚未测量。

## 事务阶段诊断

YAML 中，`experimental_write_queue: false` 禁用准入，`artifact_ledger` 仅将 Artifact 发布及 Ledger 写入排队，`true` 将这两类写入与监控写入一起串行化。
`DATABASE__SQLITE__EXPERIMENTAL_WRITE_QUEUE` 的解析独立于现有 YAML 类型。启动时写入规范形式的已识别模式，并修复此前保存的带引号布尔别名。
移除环境变量不会撤销已保存模式。

默认关闭计时。设置 `database.sqlite.experimental_write_timing: true`，对每个已测量的完成提交写入范围发出一行 `sqlite_write_timing` 日志。

- `queue_ms` 衡量进入至获取应用槽位的时间（绕过时为零）。
- `before_write_ms` 衡量准入至提交连接上首次成功编译的 INSERT、UPDATE 或 DELETE 的时间。包含连接获取、准备、读取及首次 DML 执行。`first_dml_ms` 为驱动调用部分，包含调度、SQLite 等待及 SQL 执行。
- `through_commit_ms` 衡量首次 DML 返回至外层提交成功返回。嵌套 Workspace 调用共享外层样本。`summary_ms` 单独衡量采样范围内应用或关联摘要，或使回执过期的耗时；与各阶段重叠。

不记录查询文本、参数或租户/会话标识符。只读、回滚及未设置测点的事务没有已提交写入样本。
未排队的外层事务无法由嵌套调用提升为准入事务。测量描述已完成事务，排除进入标记范围前的时间。

对于匹配前缀诊断，使用现有加速浸泡环境，并将 `LANGBOT_SOAK_TIMING_WAVES=45`、`LANGBOT_SOAK_WRITE_TIMING=1` 及 `LANGBOT_SOAK_SQLITE_WRITE_QUEUE` 设为相应值（`off`、`artifact_ledger` 或 `on`）。
这将重放原始确定性输入、GC 及节奏调度，并记录全部轮次时间（包含未命中）；以诊断标记结束，而非浸泡测试 PASS。
正常快速失败验收不设置诊断长度。
