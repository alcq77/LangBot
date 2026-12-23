# 候选版本验证记录

生产/测试候选版本：`ae58f17e8a1b215df481d4a84d0ef97b7178b356`。
本次仅补充证据，不修改生产代码或测试。
基线：`83b6b0607b426db3a35f8dbe22e556dfe96d0938`。
环境：Linux、Python 3.12.14、根目录可编辑安装的仓库内 SDK 0.7.25。

| 运行 | 结果 | 证据 |
| --- | --- | --- |
| 变更边界单元/集成/迁移及现有 Artifact/Runner 回归 | 259 项通过、133 项跳过、0 项失败；97.72 秒 | [控制台](evidence/candidate-regression.log)、[JUnit](evidence/candidate-regression.xml) |
| 必需的 `sdk_core` | 40 项通过；13 个不相关用例由测试集选择器排除 | [控制台](evidence/candidate-sdk-core.log)、[JUnit](evidence/candidate-sdk-core.xml) |
| 双 Core / 已安装 Runtime 进程验收 | 3 项跳过，未验证 | [控制台](evidence/candidate-process.log)、[JUnit](evidence/candidate-process.xml) |
| 干净候选版本 SQLite 重复冒烟 | 60 秒目标，7 轮 / 21 个用例通过，0 项跳过或失败 | [清单](evidence/rounds.ndjson)，每轮日志/XML 位于 [证据目录](evidence/) |
| LocalAgent `tests/test_agent_core.py`，隔离的已发布 SDK 0.7.23 | 36 项通过 | [控制台](evidence/localagent-released.log)、[JUnit](evidence/localagent-released.xml) |
| 相同 LocalAgent 测试集，候选 SDK 0.7.25 | 36 项通过 | [控制台](evidence/localagent-candidate.log)、[JUnit](evidence/localagent-candidate.xml) |
| Ruff 检查/格式；生成的 Workspace 代理检查 | 通过 | [lint](evidence/ruff-check.log)、[格式](evidence/ruff-format.log)、[代理](evidence/proxy-check.log) |

LocalAgent 检查先于源码提交；检查后插件/SDK 代码未变化。
259 个通过用例不含 133 个跳过用例。那些不可用的 PostgreSQL/MinIO 及迁移后端用例仍未验证。
60 秒重复测试不等于一小时或长期运行 Core 内存/GC 浸泡测试。
原始控制台/JUnit/NDJSON 文件已脱敏：仅替换私有工作区路径和主机名，未包含凭据/配置/环境变量/数据库文件。
初始失败的测试工具结果仍予保留（权限异常类及 MCP 结构化返回值解包），同时保留修正后的运行，拒绝/内容谓词未改变。独立审核还发现并修复了文件系统文本兜底、活跃运行过期/GC 保护及跨主机 MIME 查询假设问题。

## 复现

主要回归包括以下选定单元测试路径，加上所有变更的 Skill Artifact 测试及现有 Artifact 集成测试集：

```sh
uv run --no-sync pytest \
  tests/unit_tests/api/test_operation_docs.py tests/unit_tests/api/test_skill_artifact_operations.py tests/unit_tests/api/test_mcp_server.py \
  tests/unit_tests/storage/test_artifact_reader.py tests/unit_tests/storage/test_skill_artifact_resources.py \
  tests/unit_tests/storage/test_skill_resource_cache.py tests/unit_tests/storage/test_skill_resource_parallel.py \
  tests/unit_tests/test_skill_repository.py tests/unit_tests/provider/test_skill_artifact_tools.py \
  tests/unit_tests/provider/test_skill_tools.py tests/unit_tests/provider/test_litellm_convert_messages.py \
  tests/unit_tests/box/test_runner_box.py \
  tests/integration/storage/test_skill_artifacts.py tests/integration/storage/test_skill_artifact_loader.py \
  tests/integration/storage/test_artifacts.py tests/integration/storage/test_artifact_mcp.py \
  tests/integration/storage/test_artifact_run_outputs.py tests/integration/storage/test_artifact_content.py \
  tests/integration/storage/test_artifact_management.py tests/integration/storage/test_artifact_publication_policy.py \
  tests/integration/storage/test_artifact_run_inputs.py tests/integration/storage/test_input_artifact_actions.py \
  tests/integration/persistence/test_artifact_skill_migration.py tests/integration/persistence/test_migrations.py \
  tests/integration/persistence/test_migration_branch_convergence.py tools/tests/test_skill_artifact_soak.py -q
uv run --no-sync pytest tests/integration/plugin --required-suite sdk_core -q
uv run --no-sync pytest tests/e2e/test_skill_persistence_replicas.py tests/e2e/test_skill_network_runtime.py -q
```

实际重复执行命令按轮次记录在清单中。脱敏命令中的工作区路径占位符指全新检出版本的解释器。

## 剩余验收 / 支持限制

参见[交接矩阵](README.md)。尚缺：PostgreSQL/受限角色 RLS、MinIO、真实双 Core/Runtime 执行、获授权使用真实模型理解图片/PDF、完整长期负载/故障/重启浸泡测试、文档站点构建。
新引用要求基于数据库的不可变 Skill 版本，支持每资源最多 1 MiB。
旧版文件系统及无运行文本读取仍兼容。运行工具限制仍为 256 KiB/文件及 1 MiB/运行。
未授权进行合并或 SDK 发布。
