# SQLite 并发调查

## 范围与环境

LANG-397 面向 Core 4.11.6。复现使用 v4.11.5（`d6af39a83`），实现基于 master `9a65a9c5b`。
两个修订版本之间的 SQLite 管理器、资源 URL 刷新、运行台账及租户 SQL 守卫完全相同。

验证在 Linux 使用 Python 3.12.13、SQLite 3.50.4、SQLAlchemy 2.0.46 及锁定 SDK 0.7.23。
所有应用测试使用 `SPACE__DISABLE_TELEMETRY=true`、临时数据目录及独立端口。
E2E 使用真实 Core、SDK Plugin Runtime 和官方 LocalAgent；模型与工具结果为确定性测试资源，无外部服务商调用。

## 数据库锁定

`refresh_images` 在读取 URL 目录之前启动 `BEGIN IMMEDIATE`。
在 v4.11.5 中，此事务跨 OneBot `get_version_info` 以及 `get_msg` 等图片续新调用保持打开。
SQLite 只有一个数据库写者，因此等待上游调用时，无关 Agent 事件插入、状态更新及执行租约写入可耗尽默认五秒 busy timeout。
WAL 已启用；再次启用无法解决此写者冲突。

修复在上游 I/O 前释放 SQLite 事务，并使用引擎局部锁保留同引擎刷新去重。
更新使用短 immediate 事务，并将当前目录标识、URL 及最后检查时间戳与保存快照比较。另一引擎的更新结果或规范重定向优先于过期上游结果。PostgreSQL 保持原有行锁路径。
纯文本载荷不等待刷新锁，取消时释放锁。

每个 SQLite 连接还设置有界的 30 秒 busy timeout，应对并发短写突发，包括连接池销毁后重建的连接。
不会重试任意事务或隐藏 I/O 故障。

### 复现与回归证据

- 修复前存储复现在两个上游等待位置均发生 `sqlite3.OperationalError: database is locked`，包括 `INSERT INTO agent_run_event` 及 `UPDATE agent_run`。
- 相同 E2E 针对 v4.11.5 运行，在创建并发 Agent 运行时因 `database is locked` 失败。修复后四个独立会话完成，通过 Host 操作执行四个已授权工具，且在图片刷新仍等待时持久化四条 `tool.call.completed` 事件及四次完成运行。
- 两项 16 会话存储压力用例均通过。在版本识别或图片续新仍阻塞时，每个用例持久化 192 个运行事件且完成全部 16 次运行。
- 回归覆盖同引擎刷新去重、跨引擎过期结果与规范重定向、取消、池化连接设置及现有租户 SQL 验证边界。
- 合并资源 URL、运行台账、租户 UOW、插件操作、SQLite 启动/并发/回收测试集 **303 项通过，18 项 PostgreSQL 用例跳过**。此较广测试集使用隔离 tmpfs 临时目录；复现、16 会话压力及真实 LocalAgent E2E 使用磁盘支持的临时数据库。
- Ruff 检查和 Core wheel 构建通过。无需改变 SDK 或插件版本。

复现路径证明存在可达的 Core 缺陷，但并不将所有历史锁错误记录归因于该路径。

## 无法打开数据库文件

隔离 Linux 探测针对下列情况均产生相同的 `SQLITE_CANTOPEN`（14）及 `unable to open database file`：

- 缺失数据库父目录。
- 数据库目录缺少访问权限。
- 进程局部文件描述符耗尽，仅在诊断子进程中通过降低描述符限制制造该情况。

创建 SQLAlchemy 引擎后改变工作目录、销毁其连接池并重新查询 `workspaces` 成功：现有 SQLite 方言连接参数保留解析后的路径。
这排除特定工作目录假设，不排除使用错误路径启动的情况。

截断的遥测信息无法区分观察到的三种环境故障，也不能证明 Core 描述符泄漏。不引入自动创建目录、修改权限或替换数据库的措施。

## 磁盘 I/O 错误

现有错误文本无法标识失败 SQLite 操作或扩展错误码。磁盘、文件系统或挂载问题皆有可能，但仅凭该字符串无法诊断两个受影响安装。
不声称全部 33 条记录均由环境导致，也不增加重试或抑制错误。

## 租户 upsert

SQLAlchemy 2.0 将 `OnConflictDoUpdate.update_values_to_set` 存为键值元组列表；SQLAlchemy 2.1 使用映射。直接迭代映射将键传入元组结构检查，在 SQLite 和 PostgreSQL 上均导致 `unknown ON CONFLICT update shape`。
`SET_BINARY_STORAGE` Host 操作对新键使用此 upsert，已有键则使用普通 update。

守卫在迭代前将映射转换为 `.items()`。键值对结构、标识符及嵌入表达式验证保持不变。
支持的依赖范围为 `sqlalchemy[asyncio]>=2.0.40,<2.2`；锁文件仍固定 SQLAlchemy 2.0.46。
CI 显式安装 2.0.x 及 2.1.x，并使用 `uv run --no-sync`，避免锁文件掩盖兼容性失败。

在 master `c17b065bf` 上，真实 Host 操作经 `PersistenceManager` 和 `TenantUnitOfWork`，用 SQLAlchemy 2.1.8 复现新键故障，而使用 2.0.49 成功。
回归覆盖验证新键及后续更新的已提交字节与 Workspace/键标识，以及 SQLite/PostgreSQL 语句验证和租户 SQL 拒绝测试。
在 Linux/Python 3.12.13 上，SQLAlchemy 2.0.49 与 2.1.8 均通过全部 239 项租户 UOW、提交失败及插件操作回归用例。
两个环境均使用隔离临时 SQLite 数据库并禁用遥测。
2.0.49 运行使用 SQLModel 0.0.31；2.1.8 运行使用 SQLModel 0.0.48。
CI 共同解析 SQLModel 与 SQLAlchemy 并检查依赖一致性：锁定 SQLModel 0.0.31 要求 SQLAlchemy 低于 2.1，而 0.0.48 支持 2.1。

## 剩余证据

对于打开/I/O 失败，获取受影响操作系统、SQLite 扩展错误码、目录/挂载状态及失败前后描述符计数。脱敏凭据与用户载荷。

PostgreSQL 专属资源 URL 测试要求 `TEST_POSTGRES_URL`，在本环境跳过。
增量回收测试单轮预算 100 毫秒；四个自适应批次用例在本主机失败，原因是仅能完成一个批次，未修改 v4.11.5 也如此。
其代码及计时断言不变；四个用例在 tmpfs 回归运行中均通过。
