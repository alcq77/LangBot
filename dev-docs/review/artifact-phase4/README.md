# 第四阶段 Skill Artifact 验收交接

基线：`83b6b0607b426db3a35f8dbe22e556dfe96d0938`。
分支：`feat/3051-skill-artifact-resources`。
候选 SHA 和实际命令结果必须取自交付提交及日志，不能从基线或较早的第三阶段报告复制。

## 范围与设计

身份、授权、生命周期和存储决策见 [Artifact 契约](../../architecture/artifacts.md#skill-package-sources-phase-four)。
PR #3026 仍然是独立、开放的变更：其有界二进制读取、冻结修订检查及路径反例为此工作提供参考，
但未整体 cherry-pick。此阶段使用共享读取器，而非其单独的 base64/附件传输契约。

新的来源 API 明确不支持仅文件系统的 Skill 来源。这是能力限制，不是验收通过。
原有文本读取仍可用。完整 KnowledgeEngine 迁移、新存储后端、PDF 页面渲染
及 SDK 发布/打标签不在范围内。

## 必需证据矩阵

本矩阵是交接检查清单，不是测试运行记录。
仅在提供候选 SHA、确切命令、退出状态和可访问的原始证据时替换状态。
pytest 跳过、xfail 或缺少服务不视为验收通过。

| 边界 | 独立反例 / 标准 | 在可用处执行 |
| --- | --- | --- |
| 标识和存储 | v1/v2 精确摘要及字节；删除缓存、新 Core 和目录变更后旧引用可用；没有新增复制的 ContentObject | SQLite，然后 PostgreSQL/MinIO 和两个 Core 进程 |
| 来源访问 | 拒绝同一 Workspace 的其他主体、其他 Workspace、已撤销查看作用域、错误安装、跨运行/已完成运行、伪造修订及存储键 | 服务、HTTP/MCP 及已安装 Runtime |
| 归档安全 | 拒绝路径穿越、绝对路径/编码逃逸、非普通文件、格式错误/超大 ZIP 及错误文件/软件包摘要 | 独立行为测试 |
| 生命周期 | 一个软件包的两个文件/使用方；释放一个不能移除另一个；读/删/GC 竞态；软件包在引用回收后保留 | SQLite 及真实 PostgreSQL/S3 |
| 恢复 | 注册/读取/释放/删除/清理时故障；无可读的部分引用；重试安全；取消和进程重启释放临时保护 | 注入故障及真实进程终止 |
| 兼容性 | 旧版文本/未知扩展名、PNG、文本 PDF、原生视觉 PDF、不支持的模型、结构化 Provider 请求 | 单元/SDK/LocalAgent，然后授权真实模型 |
| 模式/目录 | 完整及部分模式升级/降级；租户注册表及受限角色 RLS；生成的代理/目录漂移 | SQLite 和 PostgreSQL |
| 长时间生命周期 | 定义负载、持续时长、故障频率；稳定引用/租约数量；取消/重启后最终回收 | 任务自有服务；原审查者可在 186 上运行 |

## 命令及后端要求

使用检出版本的可编辑 SDK（`uv sync --dev --frozen --python 3.12`）。
不能仅为满足依赖而更改锁文件或切换至已发布 SDK。
先运行第四阶段针对性行为测试，随后运行受影响的已有测试：

```sh
uv run --no-sync pytest tests/unit_tests/storage/test_artifact_reader.py \
  tests/unit_tests/storage/test_skill_resource_cache.py \
  tests/unit_tests/storage/test_skill_resource_parallel.py -q -rs
uv run --no-sync pytest tests/integration/storage -q -rs
uv run --no-sync pytest tests/integration/plugin --required-suite sdk_core -q -rs
uv run --no-sync python scripts/build/generate_plugin_workspace_api.py --check
```

使用 [CROSS_COMPONENT_TESTING](../../CROSS_COMPONENT_TESTING.md) 中确切的
`skill_persistence` 和 `skill_network` 命令及显式启用设置。
仅配置全新任务自有数据库/桶及绑定环回地址的服务。
不要复用未经验证的旧端口或修改其他任务环境。
没有 Docker/服务权限意味着这些行仍未执行；不阻塞本地工作。

## 重复运行工具

`tools/runners/skill_artifact_soak.py` 仅支持 Linux，
记录重复 pytest 场景的每轮日志、JUnit 及 JSON Lines Manifest。
每轮在自己的 subreaper 监管进程下运行。
超时、SIGINT 或 SIGTERM 时，监管进程清理并回收后代进程，
包括调用 `setsid()` 的脱离进程，同时保留日志和 Manifest。
即使 pytest 退出码为零，后代进程泄漏也使该轮失败。
工具还拒绝空测试集合、跳过、xfail、失败及缺失报告。
提供准确的第四阶段节点 ID；刻意不回退到无关测试。例如：

```sh
uv run --no-sync python tools/runners/skill_artifact_soak.py \
  --duration 3600 --interval 5 --output .qa/skill-artifact-soak \
  'tests/integration/storage/test_skill_artifacts.py::test_skill_artifact_fixed_version_no_copies_and_restart[sqlite-database]' \
  'tests/integration/storage/test_skill_artifacts.py::test_skill_artifact_gc_never_deletes_package_or_other_reference[sqlite-database]' \
  'tests/integration/storage/test_skill_artifacts.py::test_skill_artifact_read_lease_cancel_releases_pin[sqlite-database]'
```

每个选定场景必须断言自身生命周期/资源不变量。
封装器记录重复的全新进程行为，而非长寿命 Core 的内存稳定性。
它本身不注入故障或重启服务。
完整长时间持续负载还需要外部定义的任务自有 Core 负载及故障计划；
将该计划和资源样本与此 Manifest 一同记录。
绝不能仅将该封装器标为完整进程/GC 耐久验收。

对于真实进程运行，使用 60 分钟工作负载，包含 v1/v2 注册、有界文本/PNG/PDF 读取、
两个独立使用方及并行释放/GC。
每十个周期取消一次读取；每二十个周期重启一个 Core，并只清理其任务自有缓存。
每周期断言固定摘要和授权；最后一位读取者停止后，
等待经过配置的租约/到期边界，断言临时租约及符合回收资格的 Artifact 数量回归基线，
同时保留的 Skill 版本及其他使用方字节保持完整。
保留失败周期，而非削弱判定条件。
除非交付附有具体场景及日志，此计划仍**待实现/执行**。

## 审查交付

提供 PR URL（或补丁）、准确 head SHA、实际基线、四项设计决策、命令、
脱敏原始日志/JUnit、结果总数、运行时长/周期数和全部缺失行。
不要附认证/配置/状态/环境/数据库文件或模型凭据。
真实模型理解需独立证据；上游 429 或成功传输字节不等同于语义成功。
审查及必要验收完成前不得合并或发布版本。

## 可执行的第四阶段额外用例

以下新增/强化用例已准备就绪，可供审查者环境执行：

- `tests/integration/storage/test_skill_artifacts.py`：所有者/Workspace 隔离、
  固定修订、HTTP/MCP、无复制、运行固定/过期、取消读取、并发注册/版本删除（双方各获胜的情况）、
  事务 GC 失败及重试。
- `tests/integration/persistence/test_artifact_skill_migration.py`：部分模式防护、
  拒绝降级及完整外键连接模型模式往返。
- `tests/integration/storage/test_skill_artifact_loader.py`：
  使用文本/PNG/原生 PDF 的真实数据库支持运行加载器、SDK 内容形状及已完成运行拒绝。
- `tests/e2e/test_skill_persistence_replicas.py::test_two_core_processes_share_skill_packages_and_uploaded_media`：
  真实 HTTP、v1/v2 引用、两个 Core 实例、缓存删除/重启及安全引用删除。
  需要已有显式启用的持久化进程环境。
- `tests/e2e/test_skill_network_runtime.py`：
  已有已安装 Runtime 探针现在额外要求 Skill Artifact 标识、摘要及冻结修订。

本地开发验证使用 Linux/Python 3.12.14、可编辑 SDK 0.7.25，
以及用于已发布 SDK 0.7.23 和候选 SDK 0.7.25 的隔离 LocalAgent 环境。
后两者均通过全部 36 项 `test_agent_core.py` 用例。
`tests/integration/plugin --required-suite sdk_core` 通过选中的 40 个用例；
13 项无关用例由该套件自身的选择器取消选择。
生成的 Workspace 代理检查及 Ruff 检查/格式检查通过。未变更锁文件。

初始实现经过独立审查。修复问题包括实时运行的文件系统文本回退、
超出 TTL 的活跃运行保护，以及替换 Core 时依赖主机的 MIME 查找。
初始测试工具失败包括预期权限异常类型及 MCP 结构化结果解包；
在纠正这些测试时保留了拒绝及内容判定条件。

此处没有 PostgreSQL/MinIO 服务、Docker/Podman、授权测试模型或私有审查者环境。
相关跳过用例仍未验证；真实安装 Runtime/进程链运行、受限角色 RLS
及一小时长时间负载/故障/重启耐久性同样未验证。
未运行文档站构建。此为审查候选，而非可合并的最终验收。
