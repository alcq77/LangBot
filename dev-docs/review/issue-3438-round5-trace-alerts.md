# 问题 3438，第 5A 轮 — 操作跟踪及工作区告警

## 已复现并修复的问题

| 回归问题 | 修复前证据 | 变更 |
| --- | --- | --- |
| JSON 元数据含孤立 Unicode 代理项时，跟踪记录消失。 | 服务接受记录，但写入器记录 UTF-8 编码失败，工作区页面中应出现两条记录却为零。 | 写入器在计算哈希与插入之前，将载荷文本、资源 ID 和去重材料中的未配对代理项替换为 U+FFFD。两个记录入口均使用此写入器。 |
| 恢复信号被投递至另一告警工作进程时，机器人离线事件仍处于触发状态。 | 工作进程 A 开启事件；B 在本地缓存为空时处理恢复。SQLite 中仍然有一条触发记录。 | 即使某工作进程从未见过该事件，恢复也按照工作区与指纹查询触发事件。条件更新只统计成功解决的事件。 |
| 跨工作进程恢复后紧接着出现第二次故障时，故障被遗漏。 | 修复恢复问题后，工作进程 A 在 30 秒更新间隔内处理再次失败。数据库仍只有一条已解决事件。 | 达到创建阈值时，工作进程在抑制更新之前检查缓存事件是否仍然触发。如果旧事件已解决，可以创建新事件。 |

## 测试套件覆盖内容

跟踪套件为每个示例创建全新的 SQLite 文件，通过服务队列和单一写入器发送两批并发生产者。
读取第一页，在两个工作区各追加另一操作，然后完成原始过滤遍历并读取两份完整历史。
提交的资源 ID 提供成员归属判定依据。每页须具有预期大小和总数、严格降序的唯一 ID，以及有效哈希。
跨分页边界的相邻记录必须链接至其自身工作区内的前驱。
套件检查 SQLite 原始文本与解码记录脱敏、生成式元数据、8,192 字符值、有界差异及无法读取的已存储 JSON。

服务提供偏移游标。遍历中途追加操作时，过滤结果集保持不变。
如果结果集中新增匹配记录，偏移分页并不保证快照一致性。
此处写入器并发覆盖同一进程中共用生产写入器的生产者。

告警状态机使用两个工作进程、两个工作区和两个机器人 ID 驱动公开的失败及恢复生产者。
每步之后，将预期触发集合及事件历史与数据库、工作区作用域事件列表及心跳用量计数比较。
机器人离线规则在一个信号下即可开启事件，因此每个状态转换均有精确判定依据。
SQL 边界屏障强制两个工作进程同时尝试插入同一事件或解决同一事件。
事件控制在查询事件后暂停失败或恢复流程，以测试两种重叠顺序。
SQLite 执行每条语句，并执行部分唯一索引约束。

## 本地验证

Linux 工作树基于 `db3bd0d35609157c738ca3aab87748dc23322a5f`，Python 3.14.10、
pytest 9.0.3、Hypothesis 6.170.27 及仓库内 SDK 0.7.33。
每个测试数据使用 SQLAlchemy、aiosqlite 及临时数据库文件。
沙箱拒绝 asyncio socket pair 上的发送操作，因此 pytest 使用已有的本地管道适配器唤醒工作线程。
PostgreSQL RLS、跨进程跟踪写入及外部通知投递不在本次运行范围内。

```bash
PYTHONPATH=/tmp/langbot-r3a-wakeup .venv/bin/pytest -q \
  tests/unit_tests/test_operation_trace_*.py tests/unit_tests/test_workspace_alerts.py \
  tests/unit_tests/alerts/test_alerts_state_machine_hypothesis.py

files=(src/langbot/pkg/{operation_trace,alerts}/service.py
       tests/unit_tests/test_operation_trace_hypothesis.py
       tests/unit_tests/alerts/test_alerts_state_machine_hypothesis.py)
.venv/bin/ruff check "${files[@]}"
.venv/bin/ruff format --check "${files[@]}"
```

Pytest 报告 **71 通过、4 条警告，耗时 17.59 秒**。
Ruff 报告 **所有检查通过（All checks passed!）** 和 **4 个文件已格式化（4 files already formatted）**。
