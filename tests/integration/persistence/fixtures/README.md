# 历史模式测试数据

这些 JSON 文件含有**从历史 ORM 模块编译的 DDL**，而不是将历史修订版标记加到当前模型。
每个文件中的 `source_commit`、`source_path` 和 `revision` 记录其来源。

- `baseline_schema.json`：第一个 Alembic 基线（数据库版本 25），提交 `9cd3544d59600fcb88700d05e4b211f59ac00445`。
- `master_schema.json`：提交 `9b7ba0d64708496ace30a82866f6dbc185f089dc`，
  已发布 head 为 `0024_passkey_credentials`。
- `beta_schema.json`：提交 `03854b5d33d8b66fec4c86a77714e0e7512a31bd`，
  已发布 head 为 `0025_bot_plugin_processors`。

`test_migration_branch_convergence.py` 将相应 SQLite/PostgreSQL DDL 加载到空数据库，
执行真实祖先迁移直至确切历史修订版，写入具有代表性的记录，然后升级至统一 head。
这些回归测试中没有版本标记。历史 ORM 在 Alembic 前使用 `create_all`；
执行祖先迁移还安装 ORM 快照中不存在的 PostgreSQL RLS 和 pgvector 对象。

基线 PostgreSQL 用例遵循应用程序分阶段的旧式启动流程：
升级至 `0010_scope_resources`，创建延后创建的租户表，再升级至 head。
针对全空 PostgreSQL 数据库直接使用 Alembic **并非**产品全新安装契约；
全新用例明确从空数据库开始，创建当前 ORM 元数据并执行全部迁移。
现有表的列及已填充基线数据仍经过真实迁移。

数据探测验证保留账户/所有者成员关系、机器人路由、流水线、提供方、消息、发生冲突的机器人会话、
beta Agent/Runner 状态及插件处理器订阅、master Codex/通行密钥记录。
PostgreSQL 检查 RLS 标志/策略；SQLite 检查外键完整性。
这只是代表性的迁移覆盖，而非生产数据库克隆或穷举数据模糊测试。

PostgreSQL 测试要求 `TEST_POSTGRES_URL` 指向可丢弃的测试服务。
每个用例只创建和删除其自己的 UUID 命名模式。
优先使用可丢弃的 `pgvector/pgvector:pg16` 容器，采用仅回环端口绑定、CPU/内存限制及 tmpfs 存储。
切勿将测试套件指向生产。

含有已填充分支数据时，唯一实际执行的降级会移除无操作合并，并保留**两个**父 head。
较旧功能的降级可能破坏凭据、智能体或冲突的机器人会话，不声称其安全。

## 重新生成

从仓库根目录使用已锁定的 Python 环境及 `PYTHONPATH=src` 运行 `generate_schema_fixtures.py`。
它使用 `git show` 将历史对象读取到临时软件包，并通过 SQLAlchemy SQLite/PostgreSQL 方言编译各历史元数据集合；
绝不修改迁移或连接数据库。添加新迁移时保留这些固定历史快照，不要根据当前模型重新生成。
