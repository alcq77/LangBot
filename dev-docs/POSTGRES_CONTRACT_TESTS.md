# 一次性 PostgreSQL 契约测试

快速集成测试集有意不使用外部数据库。当前基线中，三个持久化模块共 83 个用例需要 PostgreSQL：

| 模块 | PostgreSQL 用例数 | 契约 |
| --- | ---: | --- |
| `test_pipeline_admission_postgres.py` | 27 | 真实行锁准入、租户隔离、回滚、取消及提交协调 |
| `test_rag_document_identity.py` | 34 | 持久化引擎文档标识、限定范围删除及迁移收敛 |
| `test_rag_interrupted_ingestion.py` | 22 | 摄取中断/取消、SDK 延迟写入、恢复及保留上传文件 |

另有 39 个 PostgreSQL 用例被标为慢速，由 Fast Integration Tests 排除而不是报告为跳过：

| 模块 | PostgreSQL 用例数 | 契约 |
| --- | ---: | --- |
| `test_migration_branch_convergence.py` | 7 | 真实历史/已填充数据的升级分支、认证回填及仅合并降级 |
| `test_runner_timestamps_postgres.py` | 32 | 针对元数据及已发布迁移模式的非超级用户时间戳/租约/保留契约 |

`.github/workflows/run-tests.yml` 中的 PostgreSQL Contract Tests 作业预置专用的 `pgvector/pgvector:pg16` 服务，设置两个必需的 URL 变量，并运行全部 122 个 PostgreSQL 用例。
准入测试使用独立于 RAG、收敛及时间戳测试的数据库：其已填充的 `public` 模式不得通过其他测试数据的 `schema,public` 搜索路径影响模式发现。
JUnit 检查要求每个模块达到基线用例数，并拒绝跳过、失败及错误。作业失败时仍会上传结果。SQLite 变体继续在 Fast Integration Tests 运行。

## 本地运行

使用全新的一次性数据库。准入测试数据会删除并重新创建整个 `public` 模式及创建测试运行时角色。
绝不要使用开发、预发布或生产数据库，也不要使用含有有用数据的共享数据库。

例如启动只绑定本地回环地址的隔离容器：

```bash
docker run --rm -d --name langbot-contract-pg \
  -e POSTGRES_USER=postgres -e POSTGRES_DB=langbot_test \
  -e POSTGRES_HOST_AUTH_METHOD=trust \
  -p 127.0.0.1:55432:5432 pgvector/pgvector:pg16
docker exec langbot-contract-pg pg_isready -U postgres -d langbot_test
```

等待 `pg_isready` 报告服务器接受连接后，执行：

```bash
docker exec langbot-contract-pg psql -U postgres -d postgres \
  -v ON_ERROR_STOP=1 -c 'CREATE DATABASE langbot_admission_test;'
uv sync --dev --frozen
export TEST_POSTGRES_URL=postgresql+asyncpg://postgres@localhost:55432/langbot_test
export LANGBOT_ADMISSION_TEST_URL=postgresql+asyncpg://postgres@localhost:55432/langbot_admission_test
uv run pytest \
  tests/integration/persistence/test_pipeline_admission_postgres.py \
  tests/integration/persistence/test_rag_document_identity.py \
  tests/integration/persistence/test_rag_interrupted_ingestion.py \
  tests/integration/persistence/test_migration_branch_convergence.py \
  tests/integration/persistence/test_runner_timestamps_postgres.py \
  -k postgres -q --tb=short -rs --durations=10 \
  --junitxml=postgres-contract-results.xml
docker stop langbot-contract-pg
```

信任认证仅限这个一次性的回环绑定服务。
准入测试数据需要包含字面量 `postgres@` 的 URL 来派生独立的非特权运行时角色连接。
RAG 测试数据创建并清理自己的唯一模式，收敛测试数据也是如此。
时间戳测试数据为每个用例创建唯一的非超级用户、不可绕过 RLS 的角色及其拥有的模式，测试结束后删除两者。
因此管理连接需要角色/模式创建权限。这些设置不应出现在应用配置中。

## 其他跳过类别

- 监控 PostgreSQL 单元回归由 `.github/workflows/test-migrations.yml` 中的 Migrations (PostgreSQL) 作业单独选择。
- 插件标识、编译后的 CLI 及嵌入式 SeekDB 的先决条件，请参见
  [PR #2636 的依赖契约设置](https://github.com/langbot-app/LangBot/pull/2636)。

这些剩余先决条件应明确报告，而不能视为测试通过。四项聊天处理器日志测试现在会在导入处理器之前初始化正常的应用导入依赖图，不再跳过。
