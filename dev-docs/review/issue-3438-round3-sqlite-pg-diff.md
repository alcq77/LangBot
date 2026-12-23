# 问题 3438 第 3A 轮 — SQLite 与 PostgreSQL 差分持久化

四项 Hypothesis 属性测试将每条生成的操作轨迹在 SQLite 上重放；
配置 `TEST_POSTGRES_URL` 时，也在 PostgreSQL 上重放。
每次重放使用空应用表、全新的 Host 缓存及相同虚拟 UTC 时钟。
两个数据库均须满足 Python 模型预期，随后产生一致的观测结果。
测试套件创建自身 PostgreSQL 模式，并在清理时删除该模式。

| 属性 | 模型检查内容 |
| --- | --- |
| 运行账本 | 两个工作区交错事件与取消请求、每次运行连续的序号、重放 ACK 仅生成一个审计事件、终态及重复请求中仅有一个活跃恢复子运行。事件分页须匹配模型历史的切片。工作区运行分页须按降序准确返回子运行及来源运行。运行 ID 可用于识别后端局部数值游标对应的等效分页。 |
| Runner 认领 | 每个工作区有一个排队运行。模型追踪所有者、尝试次数及过期时间，包括恰好到期时的接管、续期、释放和过期认领清理。各后端使用自身签发的令牌。旧令牌无法释放同一所有者后续持有的认领。每次操作后检查两次运行。 |
| Host 存活性 | 两个工作区中的运行属于同一 Host。对一个续期，并在原始过期时间协调另一个，须保持已续期的运行活跃、中断过期运行，并保留两个作用域注册。 |
| 每日消息配额 | 以工作区和 UTC 日期为键的计数器预测预留受理、限额拒绝、剩余配额、读取与午夜重置。检查持久计数，以及每次跨越阈值只认领并发送一条警告。投递接收器及权益均为测试替身。 |

## CI 选择

`.github/workflows/run-tests.yml` 针对可丢弃的 pgvector PostgreSQL 16 服务运行
`uv run --no-sync pytest --required-suite postgres -q --tb=short -rs --durations=10 --junitxml=postgres-contract-results.xml`。
该任务为 `langbot_test` 导出 `TEST_POSTGRES_URL`。
独立的 `LANGBOT_ADMISSION_TEST_URL` 属于准入测试数据。

工作流选择 `postgres` pytest 标记。新模块具有该标记，
且 `tests/utils/required_suites.py` 要求其四项指定契约。
必需的 PostgreSQL 运行在 URL 缺失时会在设置阶段失败。
现有分类器将 `tests/integration/persistence/` 纳入选择此任务的持久化标志中。
普通快速集成运行通过其路径及无 `slow` 标记将该模块纳入。不需要修改工作流 YAML。

## 本地证据

- 基线提交 `a222577f93bcbdeb73829298eb256faa603f9157` 加上第 3A 轮工作树变更。
  Linux、Python 3.14.10、仓库内 SDK 0.7.33、内存 SQLite 3.54.1。
- `.venv/bin/pytest tests/integration/persistence/test_differential_sqlite_postgres.py -v`
  完成，结果为 **4 通过、325 条警告，耗时 6.68 秒**。
  沙箱拒绝 aiosqlite 工作进程的 asyncio socket-pair 唤醒。
  已完成运行通过 `PYTHONPATH` 使用仅限本地的匿名管道唤醒。
- 对所有带 PostgreSQL 标记的集成文件进行必需套件收集，选中了全部四项新属性测试。
  两个变更 Python 文件的 Ruff 检查及格式检查通过。
- SQLite 符合模型预期。真实 PostgreSQL 执行及其 15 秒运行目标在此环境仍未验证。
  环境中没有 `TEST_POSTGRES_URL`、本地服务器二进制程序或可访问的 Docker Socket。
  未确认方言错误，也没有修改生产代码。
