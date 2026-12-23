# 跨组件验收

推荐合并前执行变更所影响的路径。通过的 PR 检查仅覆盖其选定的契约。每日覆盖为额外证据，不能替代已变更后端的验收。下方所有命令均在获批准的 Linux 开发主机上的仓库根目录启动。遵守活动工作区说明中的执行主机限制；本地 macOS 执行受限时，使用指定远程主机，报告不可用的验证而非回退至 Mac。

<a id="test-assets-for-developers-and-agents"></a>
## 面向开发者和 Agent 的测试资产

从受影响的用户行为及整个变更入手，而非仅未暂存文件。
比较 PR 基础版本与 `HEAD` 的合并基点（`git diff --name-status <base>...HEAD`），
然后纳入已暂存、未暂存及相关未跟踪文件（`git status --short`）。
用实际 PR 基础版本替代 `<base>`。

仓库测试布局和本地命令见 [LangBot 质量工具](../tools/README.md)。
使用本指南为变更的产品边界选择验收路径。

| 变更内容 | 应使用的现有资产 |
| --- | --- |
| 本地计算、策略边界或状态转换 | 快速迭代采用针对性 pytest 节点；更广泛本地反馈使用 `make test-quick` |
| 跨进程边界的 Core/SDK/API/Runtime | 使用[受影响边界的必需套件](#choose-the-real-acceptance-path)。独立回归运行见[回归配置](../tools/docs/regression.md#configured-regression-suites)。 |
| 可见 WebUI 或 Debug Chat 流程 | 从 `skills/` 运行 `bin/lbs suite list` 和 `bin/lbs test plan <case-id>`。从目标实例采集 UI 及后端证据。[浏览器 QA 设置](../skills/README.md) |
| 回归测试工具已支持的用户可见回归 | 新增场景前，在[契约目录](../tools/contracts/regression_contracts.json)中查找稳定行为 ID 及其证据绑定 |

交接时列出行为、测试命令、候选 SHA 或未提交变更状态、实际环境、判定及证据文件或运行链接。
单独标记缺失、跳过或被环境阻塞的用例。无关套件通过、没有对应制品的手动证据标签，或仅模拟响应，
都不是用户路径可用的证明。此清单是建议性的，不增加必需 PR 检查。

除非测试不同集成边界，否则每个断言保持一个明确的所有者。合并测试时保留状态、输出、状态数据及副作用上的差异。
退役测试前，在同一生产 SHA 上比较前后套件，使用已知错误的对照或选定的语义变异体；
即使行覆盖率不变，也须保留不同的失败。参见[有界变异实验](review/p0-mutations-20261116.md)，了解检测出的变更、跳过及无结论运行之间的区别。

<a id="ci-tiers-and-evidence"></a>
## CI 层级与证据

[Core Smoke](../.github/workflows/core-smoke.yml) 仍在每个 PR 及受保护分支推送时运行；
仅涉及文档以及软件栈从不读取的其他文件的 PR 跳过工具测试与运行时冒烟。
其 `Regression tools` 和 `Core smoke (60s)` 检查名称不变，`CLAAssistant` 也不变。
冒烟测试使用真实 Core、已安装 Runtime 和插件、Runner，以及配置的 Docker Box/文件投递路径。
必需冒烟检查还等待下方选定 P0 门槛。绿色选择器或覆盖率摘要不能替代验收。

| 以前的检查 | #3055 后的 PR 路径 | 每日全量 / 手动路径 |
| --- | --- | --- |
| Core 单元及冒烟 | 受影响的 3.12 套件；广泛变更使用全量覆盖，兼容性输入使用 3.11–3.14 | 定时运行 3.11 和 3.14，上海时区周日增加 3.12 和 3.13。覆盖率在 3.14 上采集。手动全量运行保留四个版本，在 3.12 上采集覆盖率 |
| Core 与仓库内 SDK | 退役重复的单元及冒烟检查；在主 Core 任务断言本地 SDK 导入；受影响变更上执行 SDK 协议及 Runtime Artifact 契约 | 同样的显式 SDK 来源及两项契约 |
| 快速集成、SQLAlchemy、Core 浏览器及 Box | 主 Python 任务中的限定范围集成；选定时保留独立广泛集成、数据库、浏览器、安全、Runner 及 Box 路径 | 完整集成、SQLAlchemy 变体、PostgreSQL、浏览器启动及 LocalAgent/Box |
| 依赖契约 | 按受影响边界独立路由编译后的 CLI/HTTP、已发布插件身份及 SeekDB | 全部三项；独立环境及必需结果 |
| SQLite 与 PostgreSQL 迁移 | 存储/schema/Core 共享或 CI/依赖变更时选择；使用严格 JUnit 证据运行原始迁移路径 | 两种数据库引擎，不允许跳过必需用例 |
| SDK 矩阵与独立检查 | 保留 SDK、打包及共享兼容性选择 | 定时运行 3.10 和 3.14，上海时区周日及手动全量执行全部五个版本。软件包、Windows 及 Docker Box 验收保持独立 |
| 前端 lint、i18n 与浏览器 | 一次安装用于 lint、键一致性、类型检查、单元测试及开发浏览器场景；真实 Core/Chromium 接线为单独 Core 边界测试 | 增加生产 bundle；仅用于开发的原始测试 fixture 无法使用该 bundle |
| 官方插件 | 按使用方路由；Runner 与 KnowledgeEngine 保留单独的已发布/候选环境，包括 LocalAgent/LangRAG；保留独立复现入口 | 两组的已发布/候选检查以及 misc 与目录 |
| Core 打包 | 打包变更时检查 tar/wheel/source/Docker 排除项；镜像依赖、SDK、部署及构建配置变更时构建生产镜像。插件/工具变更保留轻量排除检查 | 完整生产镜像构建、SHA、镜像、校验和及已安装 SDK 元数据 |
| 每日负载与恢复 | 保留针对性 PR 冒烟及文件交换检查 | 在 SQLite 与 PostgreSQL 上定时进行[压力及恢复](../tools/docs/regression.md#daily-mixed-workload-contracts-and-faults)、API、故障、n8n 与持久化。全量运行包括 Workflow E2E、远程 Runner 文件及已上传 Artifact 恢复。Dify 在定时运行中为必需，手动运行中选择加入 |

主解释器运行 Core/SDK 协议及 Runtime artifact 契约。
SDK 来源验证成功后，即使前面的测试失败，独立选定步骤仍运行。
每个失败步骤均使任务持续红色。
定时快速集成将 SQLite 迁移委托给必需迁移任务。
全量前端运行在自己的 JUnit 子集中验证定时规格。
调度器任务保留单独后端 E2E，并进行 600 秒持续清理测试。

全量持久化验收分别针对 PostgreSQL 内联存储及 PostgreSQL 配合 MinIO 运行八项 GC、租约、引用及副本用例。
单独检查 `artifact-gc.xml` 中的 16 项必需用例，与双 Core 上传运行区分。

可选 PR 任务可有意不选择；选定任务必须成功。
基于 Git 的选择器检查从完整基础版本到测试合并的 diff 以及移动的两端。
diff 错误时选择所有边界。
非必需 docs、前端、SDK 和插件工作流也使用 Actions 原生路径过滤器；
GitHub 对这些过滤器最多评估 300 个路径。
共享工作流/依赖采取更广泛检查；非常大的变更需显式运行完整矩阵。
不要通过变更分支保护来补偿跳过的可选任务。

在实际分支/标签上使用 `validation_scope=full` 与 `extended_load=true`
运行 [Daily Endurance](../.github/workflows/daily-endurance.yml)，以获得完整解释器矩阵、迁移和更长混合负载。
普通合并由 PR 关键上下文决定，而非每日运行。认定矩阵完成前确认测试 SHA 及最终 `Daily regression verdict`。
`workload_only` 选项有意省略矩阵；没有 `require_live_dify` 时，手动运行不构成 Dify 验收。
现有发布打包/锁定版本检查仍适用；全量验证入口不发布。
从各任务下载 pytest JUnit、浏览器结果、SDK 来源、镜像元数据及负载判定。
必需套件的前置条件失败、零迁移用例、skip 或 xfail 均属于未完成验收。

比较变更时，使用相同事件类型及变更范围，记录每个工作流/任务链接和 SHA，
从已执行任务计数中排除跳过项，单独报告取消。
任务排队时间定义为任务创建到启动；执行时间为启动到完成；任务分钟数为其执行时间总和；
整体挂钟时间为首个工作流创建到最后一个工作流完成。
不将 PR-target 维护任务或 push 运行计为 PR 运行；单独列出。
[#3054 基线](https://github.com/langbot-app/LangBot/actions/runs/43878251084)
为 12 个 PR 工作流、32 个已执行任务、69.78 任务分钟及端到端 22 分 28 秒；
一次重复的同 SHA Unit Tests push 另消耗 42.95 任务分钟。
不能通过减去任务分钟推断新的挂钟时间：并行度、串行设置及 runner 排队会改变关键路径。
P0 前置条件在该基线后添加；新的普通 PR 测量须包含其选择及运行时间。

<a id="p0-pull-request-acceptance"></a>
## P0 PR 验收

`core-smoke.yml` 并行运行 `p0-acceptance.yml` 和 `Core runtime smoke`。
必需 `Core smoke (60s)` 检查等待两者成功。
后端/SDK/依赖/工作流变更选择全部 P0 路径；
仅测试变更选择相应受影响边界。文档及仅 WebUI 变更不选择后端验收。
选定任务必须成功；环境缺失、任务失败、取消或跳过必需用例阻塞现有必需冒烟状态。
此工作流合并后无需在线分支规则变更。

- `persistence-acceptance.yml` 与 Daily Endurance 共享。运行真实 Core/Plugin Runtime/Box 文件投递及 PG/MinIO/双 Core 恢复。
- `p0_permissions` 运行真实 Core/Runtime/SDK 安装、确认、升级、卸载/重装、运行中撤销及 HTTP/MCP 密钥撤销。另检查跨 Workspace 独立数据库回读。
- `p0_image` 使用生产 Dockerfile 的候选镜像及已发布 `rockchin/langbot:v4.11.7` 基线。
  植入旧 Skill 版本和图片、升级、移除旧源码路径、替换 Core 及 Runtime 容器，检查保留内容及新安装插件授权。
  独立空卷检查生成的持久化/网络默认值。容器仅发布回环 HTTP 端口。验证不会重建缺失数据。

对于 Linux 镜像验收，设置 `LANGBOT_IMAGE_CANDIDATE` 和
`LANGBOT_IMAGE_PREVIOUS`，然后运行：

```sh
uv run --no-sync pytest tests/e2e/test_image_upgrade.py --required-suite p0_image -q -rs
LANGBOT_PERMISSION_E2E=1 uv run --no-sync pytest \
  tests/integration/api/test_plugin_permission_lifecycle.py \
  tests/integration/api/test_application_foundation.py --required-suite p0_permissions -q -rs
```

镜像测试接受 `LANGBOT_TEST_DOCKER_COMMAND` 作为获批准的 Docker CLI 调用（默认 `docker`）。
Core 及 Runtime 在任务所有的 Docker 网络上运行，遵循生产 Compose 拓扑。
日志保留在 `.qa/image-upgrade` 中。权限进程证据保留在 `.qa/permissions` 下。
私有种子状态和认证材料不作为 CI 证据上传。
这些路径不证明真实模型理解、非 host Box 后端行为或与每个历史版本的兼容性。

<a id="shared-sdk-api-and-runtime-changes"></a>
## 共享 SDK、API 与 Runtime 变更

标准 Core `uv sync` 通过根目录本地源码声明安装此 checkout 中 `sdk/` 的 SDK。
测试协调变更无需 overlay 或 SDK 发布：

```sh
uv sync --dev --frozen
uv run --no-sync pytest tests/integration/plugin --required-suite sdk_core -q -rs
```

这执行 Core/SDK action 路由、文件 envelope 及取消契约。
使用真实 SDK 处理器，配合本地传输和显式服务替身；不证明完整进程文件投递。
还要运行 `sdk/` 下受影响的 SDK 测试。

Runner 与 KnowledgeEngine 工作流在受影响的 Core 及 SDK 变更时触发；LocalAgent 与 LangRAG 另保留独立手动入口。
它们保留已发布 SDK 路径，随后针对现有官方插件使用方测试候选 SDK。
Runner RPC 测试在各插件实际解释器中检查其声明依赖。不要重写全部插件锁定版本以满足候选 SDK。
若插件超出候选声明的支持范围，需显式作兼容性决策，而非强制升级。
复现这些测试时遵循各工作流的独立依赖设置。

<a id="choose-the-real-acceptance-path"></a>
## 选择真实验收路径

| 变更行为 | 必需开发者验收 | 环境 |
| --- | --- | --- |
| 文件导入/导出、Runtime envelope、持久授权、回复投递 | 下方 `network_plugin` | 回环地址上的完整 Core + Plugin Runtime + 已安装测试 Runner + Box；host 是无需账号的基线 |
| Artifact 服务、附件读取、Runner 输出或保留历史 | [Artifact QA](ARTIFACT_QA.md) | 确定性媒体、真实 TCP/Runner、LocalAgent 压缩及单独选择加入的加速耐久测试 |
| 已上传 Artifact 保留、下载、跨进程迁移或清理 | 下方 `artifact_persistence` | 一次性 PostgreSQL + MinIO、两个文件根目录分开的 Core 进程；CI 中仅 Full Daily |
| Skill 发布、内容别名、媒体、缓存或数据库 schema | 下方 `skill_persistence` | 一次性 PostgreSQL + MinIO 和两个真实 Core 进程；包括 SQLite、PostgreSQL 与具名 S3 副本、CAS、保留版本、迁移/RLS、重启及清除缓存后的恢复 |
| 网络 Skill 执行、资源读取或草稿注册 | 下方 `skill_network` | 两个真实 Core 进程，独立 Plugin/Box Runtime 且无共享 Skill/Workspace 根目录；覆盖发布、注册、授权、重启及取消的运行 pin |
| Box 后端执行、挂载、会话或文件传输 | 相关 `sdk/tests/box` 及 Core Box 测试；在变更的受支持后端重复网络投递 | 按情况使用 Docker/Podman、nsjail 或 E2B；host 成功不证明另一后端行为 |

```sh
LANGBOT_NETWORK_PLUGIN_E2E=1 LANGBOT_CORE_NETWORK_BACKEND=host \
  uv run --no-sync pytest tests/e2e/test_network_file_plugin_runtime.py \
  --required-suite network_plugin -q -rs --junitxml=network-plugin.xml

# Both PostgreSQL URLs must point to task-owned disposable databases.
# The two-Core database must be fresh; the integration database needs schema/role creation.
export LANGBOT_PERSISTENCE_POSTGRES_URL='postgresql+asyncpg://postgres@127.0.0.1:5432/langbot_test'
export LANGBOT_PERSISTENCE_CORE_POSTGRES_URL='postgresql+asyncpg://postgres@127.0.0.1:5432/langbot_core'
export LANGBOT_PERSISTENCE_MINIO_ENDPOINT='http://127.0.0.1:9000'
# Supply LANGBOT_PERSISTENCE_MINIO_ACCESS_KEY and LANGBOT_PERSISTENCE_MINIO_SECRET_KEY.
export LANGBOT_PERSISTENCE_CORE_E2E=1
uv run --no-sync pytest tests/integration/skill/test_persistent_skill_replicas.py \
  tests/integration/skill/test_legacy_skill_migration.py tests/integration/storage/test_legacy_storage_migration.py \
  tests/integration/persistence/test_skill_content_postgres.py tests/e2e/test_skill_persistence_replicas.py \
  --required-suite skill_persistence -q -rs --junitxml=skill-persistence.xml

# Use another fresh task-owned database for this independent pair of Core processes.
export LANGBOT_PERSISTENCE_CORE_POSTGRES_URL='postgresql+asyncpg://postgres@127.0.0.1:5432/langbot_skill_network'
LANGBOT_SKILL_NETWORK_E2E=1 uv run --no-sync pytest tests/e2e/test_skill_network_runtime.py \
  --required-suite skill_network -q -rs --junitxml=skill-network.xml

# Use a third fresh task-owned database and the disposable MinIO configured above.
export LANGBOT_PERSISTENCE_CORE_POSTGRES_URL='postgresql+asyncpg://postgres@127.0.0.1:5432/langbot_artifact_upload'
LANGBOT_ARTIFACT_CORE_S3=1 uv run --no-sync pytest tests/e2e/test_artifact_persistence.py \
  --required-suite artifact_persistence -q -rs --junitxml=artifact-persistence.xml
```

`tests/utils/required_suites.py` 强制实施选定行为义务，拒绝缺失用例、skip、xfail 及 xpass。
不要使用 `-k`、`-m` 或 `--deselect` 将部分执行变成验收。
上述显式路径保持测试收集范围较窄；缺失必需契约时套件仍会失败。

对实际旧版 Core 升级，还运行 `tests/e2e/test_skill_legacy_upgrade.py`，
并配置 `LANGBOT_UPGRADE_OLD_SOURCE`、`LANGBOT_UPGRADE_OLD_PYTHON`（使用其自身旧 SDK）
及 `LANGBOT_UPGRADE_POSTGRES_URL`。
通过 `LANGBOT_FRESH_POSTGRES_URL` 提供第二个新数据库，以检查生成模板的默认值。
此路径执行旧 Core HTTP 写入、迁移、源卷移除、重启和第二个 Core。
此处禁用 Box；Runtime 验收仍为单独网络套件。
普通每日套件不配置历史 Core 解释器。

`daily-endurance.yml` 在 GitHub 托管 Linux 上调用同一可复用持久化验收，
使用本地 SDK 及临时回环 PostgreSQL/MinIO 服务。
仅定时及全量手动 Daily 运行选择加入已上传 Artifact 路径；
现有 P0 持久化检查及仅负载运行保持之前范围。
混合媒体及耐久路径留在专用工作流中；通用严格启动测试不会收集其选择加入的用例。
其他耐久/API/服务商任务保留现有范围。

对于平台沙箱计量，分别使用 Core 与 SDK 测试根目录。

```sh
uv run --no-sync pytest -q tests/unit_tests/box/test_cloud_sandbox_billing.py \
  tests/unit_tests/box/test_box_admission.py tests/unit_tests/agent/test_managed_box_turn.py
(cd sdk && uv run pytest -q tests/box/test_platform_usage.py tests/box/test_managed_e2b_recovery.py)
```

SDK 测试使用本地服务商 API 和持久发件箱。
检查原始价格修订、不同事件 ID、暂停时间不计费及写入失败时游标不前进。
Core 测试验证余额门槛、凭据来源、拒绝批次后的重试及并发 flush。
测试报告器从不向 Space 发送扣款。启用任何新增付费服务商之前，在指定计费环境中单独测试真实结算。

对于托管 OpenSandbox，配置一次性账号，强制网络关闭，使用可信镜像及持久私有 Box 数据目录。
设置 [Box 配置](../docs/en/usage/sandbox/config.mdx#opensandbox)中的三个运营者连接变量。
保持自托管卷及 Workspace profile 标志未设置。
使用安装了 OpenSandbox extra 的开发环境。

```sh
export LANGBOT_OPENSANDBOX_CLOUD=1 LANGBOT_OPENSANDBOX_EGRESS_MODE=dns+nft
export LANGBOT_TEST_OPENSANDBOX_BILLING=1
python -m pytest tests/unit_tests/box/test_cloud_sandbox_billing.py -k live_opensandbox -q
(cd sdk && python -m pytest tests/box/test_opensandbox_managed.py -q)
```

要求资金不足的启动被拒绝、真实 Runner 命令、确认的用量事件、
暂停与恢复间不重叠的窗口、稳定的 `session_generation`、不含暂停间隔的累计活动毫秒数、
内存压力下有界的暂停分配数量，以及重启时仅删除已记录沙箱。
验证没有残留测试沙箱。Core fixture 使用测试报告器。
Space 仓库负责选择加入的带签名 HTTP 结算测试，使用隔离 PostgreSQL。
测试自托管后端前取消 Cloud 标志。

对于后端变更，在 SDK 开发环境中运行 `sdk/tests/box/test_runtime.py`。
其合成服务商覆盖限定作用域的探测、自动选择、存储不匹配，以及关闭和卷重置顺序。
在检查可选服务商之前，在 host 及 Docker 上运行相同已安装 Runner 和文件投递套件。
使用已发布 SDK 和仓库内 SDK 分别运行官方 Runner 套件，不安装可选服务商。

对于 OpenSandbox，遵循 [Box 配置](../docs/en/usage/sandbox/config.mdx#opensandbox)，
在获授权测试服务上设置 `LANGBOT_CORE_NETWORK_BACKEND=opensandbox` 及
`LANGBOT_NETWORK_PLUGIN_E2E=1` 运行网络套件。
使用 `uv sync --dev --extra opensandbox --frozen` 安装 extra。
使用同一后端重复 `tests/unit_tests/box/test_network_file_transfer.py`。
对于 SDK 文件冒烟，设置 `LANGBOT_FILE_TRANSFER_BACKEND=opensandbox` 并运行
`pytest sdk/tests/e2e/test_box_file_transfer_live.py::test_single_sandbox_file_transfer`。
对于 Box 与 OpenSandbox 共享单个 Docker daemon 的情况，使用 `LANGBOT_OPENSANDBOX_DOCKER_VOLUMES=1` 选择加入。
运行整个 SDK 文件冒烟模块检查离线 wheel 及重置用例，
随后设置 `LANGBOT_NETWORK_AGENT_WORKSPACES=1` 重复网络套件，以验证重启及对话隔离。
对于远程 Docker 快照，取消 `LANGBOT_OPENSANDBOX_DOCKER_VOLUMES` 并使用
`LANGBOT_OPENSANDBOX_STORAGE=snapshot`。分别带和不带
`LANGBOT_OPENSANDBOX_PAUSE_SECONDS=60` 重复 SDK 文件冒烟。
它检查活动所有者恢复、本地 Python wheel、恢复运行及已验证删除。
使用 `LANGBOT_TEST_EXTERNAL_BOX=1` 和 `LANGBOT_NETWORK_AGENT_WORKSPACES=1`
重复 network_plugin，重启独立认证的 Box 进程。该运行中 Core 不接收服务商设置。
在运营者验证的 dns+nft 服务器上，额外设置
`LANGBOT_OPENSANDBOX_EGRESS_MODE=dns+nft` 和 `LANGBOT_TEST_OPENSANDBOX_OFFLINE=1`。
这些均为隔离服务上的选择加入检查。
不证明生产路由、快照容量、计费兼容性或跨主机 TLS。
该套件覆盖已安装 Runner、授权、文件投递及服务商清理。
SDK 开发套件在无真实服务时运行服务商契约测试。

对于显式模型验收，使用具有已验证 `dns+nft` 出站访问控制的隔离快照服务以及获批准的支持工具调用的模型。
配置 [Artifact QA](ARTIFACT_QA.md) 所述的四项真实服务商设置及上述 OpenSandbox Runtime 设置。
凭据保留在 checkout 之外。

```sh
LANGBOT_OPENSANDBOX_STORAGE=snapshot LANGBOT_OPENSANDBOX_EGRESS_MODE=dns+nft \
  LANGBOT_LEGACY_PLUGIN_ROOT="$PWD/plugins" LANGBOT_LIVE_LOCALAGENT_OPENSANDBOX=1 \
  uv run --no-sync pytest -q tests/manual/local_agent_opensandbox.py --tb=short
```

已签名 HTTP Bot 向安装的 LocalAgent 发送合成库存数据。
测试将返回 CSV 与独立求和结果对比，重启 Core 及外部 Box worker，
检查第二位用户的隔离，并在替换沙箱中重新运行已保存脚本。
验证三个终止台账记录、工具执行及 Workspace 删除。
测试消耗模型及沙箱资源，仅在显式请求时运行。
部署特定的服务商适配器可以复用 `run_scenario`，用真实模型请求器替代标准 LiteLLM 配置。

对于 nsjail，使用已准备好的主机及其委派的 `LANGBOT_NSJAIL_CGROUP_V1_PARENT`。
对于 E2B，使用显式授权的 `E2B_API_KEY`、`E2B_API_URL`、`E2B_SANDBOX_URL` 及可选 `E2B_TEMPLATE`。
为同一网络套件设置 `LANGBOT_CORE_NETWORK_BACKEND=nsjail` 或 `e2b`。
不要添加凭据、更改机器配置或将私有开发机器暴露为公共 PR 代码的 runner。
在具备合适专用基础设施之前，这些后端运行仍为开发者验收。

记录候选 SHA、SDK 来源/版本、不含秘密的实际服务/后端配置、命令及退出状态、JUnit/日志证据，以及未验证范围。
环境失败与产品失败分别报告。缺少环境或跳过用例意味着相关验收未完成。
