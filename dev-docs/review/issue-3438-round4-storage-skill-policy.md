# Issue 3438 第 4B 轮：存储、Skill 发布及消息策略

## 修复

| 回归 | 基线版本上的证据 | 变更 |
| --- | --- | --- |
| 区域 S3 Bucket 创建 | 在 `eu-west-1` 使用空 Moto 账户初始化服务商时抛出 `IllegalLocationConstraintException`。 | 在 `us-east-1` 以外创建 Bucket 时，使用客户端区域作为位置约束。回归测试读回 Bucket 位置。现有测试集覆盖默认区域创建与复用。 |
| 消息策略中的非有限数值 | API 验证器接受字符串 `NaN`、`inf` 和 `1e999` 作为最大回复延迟。运行时将此延迟传给 `asyncio.sleep`。 | 写验证在数值转换之后、范围比较之前拒绝非有限浮点数。回归测试同时检查负无穷的诊断信息。 |

CAS 与清理实验在现有实现下通过。

## 测试集检查内容

- **存储。** 每个 Hypothesis 轨迹从空本地目录、全新 Moto Bucket 和独立 Python 映射开始。两个服务商接收相同操作。测试检查字节、覆盖写、空载荷、存在性、有界读取错误及每个存活键的最终内容。服务商接口没有列表方法。列表步骤将文件系统清单及 S3 `list_objects_v2` 与映射比较。读取缺失对象时，本地抛出 `FileNotFoundError`，S3 抛出 `NoSuchKey`。删除缺失对象时，本地抛出错误，S3 成功。测试检查这些原生结果及最终对象缺失。
- **路径与媒体。** 原始本地验证拒绝超根路径及含 NUL 路径。在 Workspace 存储边界，路径遍历组件、反斜杠、NUL、前导斜杠、Unicode 及重复斜杠产生不同对象键，并在两个后端分别往返。在文件支持的 SQLite 上，脱敏后的游标写入失败会回滚数据行。重试只脱敏拥有的事件一次，保留其外部媒体引用，并保持无父运行的孤立事件不变。内联清理使历史记录中的嵌入数据过期。物理媒体缓存逐出拥有独立时间及大小策略。
- **Skill。** 两个仓库实例共享基于文件的 SQLite 数据库。asyncio 事件在已验证草稿进行最终 CAS 前将其暂停。竞争发布或删除可以在此期间获胜。测试检查失败方的冲突、获胜方的文件字节、删除后已保留修订版读取，以及与第二个 Workspace 内同名 Skill 的隔离。生成的历史在两个 Workspace 中交错发布、尝试使用过期基线及删除，并于每步之后比较两者的当前修订版。生成的无效名称及资源路径必须验证失败，且原始资源仍可读取。现有副本集成测试覆盖 HTTP 冲突映射。
- **消息策略。** 生成的部分机器人与路由策略选择生效访问列表，并替换或继承其条目。基准结合精确 ID、类型通配符、发送者通配符、近似未命中、列表模式、群聊与私聊、群前缀选择及命令绕过。通过运行时准入检查丢弃原因及结果消息文本。第二项属性测试检查已存值类型转换的幂等性、畸形值保留及严格写入验证。
- **CI 选择。** 仅 Skill 源码变更现在会选中 `tests/unit_tests/skill/`。存储及消息策略变更已能选中包含其新增属性测试的目录。

## 验证

Linux 工作树基于 `f3493b3a057b26475a36476b8a5d7fb41286be57`，Python 3.14.10、仓库内 SDK 0.7.33、Moto 5.2.1 及 Hypothesis 6.170.27。测试使用仓库虚拟环境。Moto 使用测试凭据拦截 S3 调用。本地沙箱拒绝事件循环套接字唤醒，因此运行时在 `PYTHONPATH` 上使用临时 `sitecustomize.py`，将选择器等待限制为 1 毫秒。未改动仓库文件或应用方法。

```bash
new=(
  tests/unit_tests/storage/test_storage_differential_hypothesis.py
  tests/unit_tests/skill/test_skill_cas_race_hypothesis.py
  tests/unit_tests/pipeline/test_message_policy_hypothesis.py
)
.venv/bin/pytest -q "${new[@]}"
.venv/bin/pytest -q tests/unit_tests/{storage,skill,message_policy} tests/unit_tests/test_skill_*.py \
  tests/unit_tests/{api/test_skill_package_publish,api/service/test_bot_message_policy,persistence/test_bot_message_policy_migration,telemetry/test_message_policy,pipeline/test_bansess,pipeline/test_resprule,pipeline/test_message_policy_hypothesis}.py
.venv/bin/pytest -q -rs tests/integration/skill/test_persistent_skill_replicas.py
.venv/bin/pytest -q tools/tests/test_ci_workflows.py
changed=(tools/ci_core_tests.py src/langbot/pkg/{message_policy/schema,storage/providers/s3storage}.py "${new[@]}")
.venv/bin/ruff check "${changed[@]}"
.venv/bin/ruff format --check "${changed[@]}"
```

| 运行 | 结果 |
| --- | --- |
| 三个新模块 | 18 项通过，1297 条警告，耗时 17.58 秒 |
| 新增及相关单元测试联合运行 | 502 项通过、15 项跳过、3817 条警告，耗时 157.22 秒。所有跳过均为要求 `TEST_POSTGRES_URL` 的 PostgreSQL 迁移变体。 |
| CI 工作流测试 | 15 项通过，耗时 2.84 秒 |
| Skill 与媒体副本集成 | 2 项通过、4 项跳过、593 条警告，耗时 14.09 秒 |
| Ruff | 全部检查通过，6 个 Python 文件均已符合格式。 |

两个 SQLite 副本用例均运行。四个 PostgreSQL/数据库和 PostgreSQL/MinIO 用例因缺少一次性 PostgreSQL URL 而跳过。真实 S3、PostgreSQL RLS、MinIO 和独立 Core 操作系统进程不在已验证范围。
