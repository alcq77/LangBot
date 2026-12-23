# Artifact 质量保障：确定性检查与混合附件耐久测试

范围：Artifact 服务、Agent 的附件读取及 Runner 输出（[#3063](https://github.com/langbot-app/LangBot/issues/3063)、[#3051](https://github.com/langbot-app/LangBot/issues/3051) 的第 1–3 阶段）。本运行手册不覆盖 Skill、知识库及其他第 4 阶段以后的使用方。矩阵中的条目是必须执行的测试要求，并不代表已经通过。只有记录针对候选版本的实际证据后，才可称之为已验证。

## 准入门槛与场景矩阵

| 场景 | 必须提供的证明 | 测试路径 |
| --- | --- | --- |
| 混合 PNG/JPEG、文本 PDF 与纯图像 PDF；每条消息含多个文件；并发会话；同一会话中的后续读取 | 合法且可解码的测试样本；精确的摘要及字节；文本提取结果包含预期正文标记；提示词和元数据中均不存在标记；无跨会话标记 | 确定性附件契约与 TCP 验收 |
| 文件名相同、字节不同；不同主体提供相同字节 | 每个文件的精确摘要，并拒绝借用引用（包括同一 Workspace 内不同用户间和跨 Workspace 的情况）；接受缓存或去重命中之前检查引用与授权 | 确定性 TCP 验收及存储隔离契约 |
| 上传、读取、Runner 输出、保留、运行后读取/下载、释放及回收 | 验证传输字节与 SHA-256，而不只是成功状态码；分别检查持久化、不可访问和物理回收状态 | TCP 验收与加速耐久测试 |
| 历史压缩、重新连接与 Core 替换 | 验证旧的授权引用、替换后的精确内容，以及普通保留历史和日志中没有完整媒体或大型 base64；单纯新建 HTTP 客户端并非 WebSocket 重连 | LocalAgent 压缩与 TCP Core 替换；WebSocket 重连必须另行证明 |
| 读取/提交/释放/过期/GC 竞争；取消与另一会话的活动引用竞争 | 使用同步屏障或观测实际重叠；A 的取消不改变 B 的合法引用；过期或撤销权限后不得利用此前缓存状态满足访问 | 确定性生命周期测试及重复耐久测试；不得根据顺序调用推断 |
| 损坏/截断的 PDF、伪造 MIME、页数/大小限制、超时、取消与后端故障 | 确认预期的具体错误，验证没有活动引用或部分提交的引用泄漏，并证明正常的相邻请求仍能工作 | 读取限制、故障/生命周期检查及一次性对象存储重试 |
| PDF 原生支持、文本提取或不支持 | 检查发送到下游的表示形式，单独检查语义内容，并在不支持时明确返回结果而非空白或编造输出 | 确定性检查及独立的真实服务商样本 |
| 压力下加速 TTL 与清理 | 增加测试所有的记录的年龄，证明在并发活动中经过多轮自主清理，保留保护条件，并在负载结束后清空积压 | 独立四小时加速路径 |

确定性证据与真实服务商证据必须分开：

* GitHub 的 `Artifact QA` 工作流无需模型凭据即可检查范围内的 PR。它使用锁定的 Core checkout，并验证导入的 SDK 为仓库内的副本。它对 SQLite/database 场景执行 reader/HTTP/MCP 检查，并针对分别启动的 Core 与 Runtime 使用 host Box fixture 运行 TCP 套件。已安装的 LocalAgent 压缩测试使用确定性服务商，并在实际压缩检查点后检查对旧 PDF 文本的后续有界读取。CI 门槛拒绝 JUnit 输出缺失、跳过用例、预期失败和测试失败。它不证明 Docker/nsjail/E2B 兼容性、多主机部署、真实模型理解或长期行为。
* 在 Linux 本地运行时，使用 `uv sync --dev --frozen` 以及工作流中的同样三条 pytest 命令。三次运行均应复现工作流环境。特别要关闭启动时的发布检查、Space Models 和遥测，并使用指向回环地址的 Space URL，保证确定性测试从不联系 Space。TCP 运行设置 `LANGBOT_ARTIFACT_MIXED_E2E=1`、`LANGBOT_NETWORK_PLUGIN_E2E=1` 和 `LANGBOT_CORE_NETWORK_BACKEND=host`。此路径使用测试所有的服务及 fixture，不使用生产资源。
* 对象存储验收使用仓库的[跨组件测试指南](CROSS_COMPONENT_TESTING.md)配置一次性 PostgreSQL/MinIO。执行相同的相关字节/所有权/生命周期断言，分别标识数据库内容和具名 S3 内容。与 SQLite 结果分别报告。绝不可复用生产数据库、存储桶或账号。若某个进程级场景无法在两种存储上均执行，应记录该缺口，而不是将集成客户端测试算作相同边界的测试。
* 真实服务商验证是独立、主动选择加入且有界的样本测试，须记录模型、请求器、能力及获批的测试凭据。使用合成 PNG、JPEG、文本 PDF 和视觉编码的扫描件；先验证字节确实到达服务商请求，再将响应与只存在于正文中的标记比较。纯文本服务商明确拒绝扫描件是有效的不支持结果，而不是视觉理解通过。限流（如 429）、出站超时和服务商中断须与产品结果分开统计。绝不可暴露秘密值或上传原始服务商请求。

### 可选的真实服务商样本

在模型、端点和有限样本费用获批准后，通过批准的秘密注入机制，将
`LANGBOT_ARTIFACT_LIVE_API_KEY`、`LANGBOT_ARTIFACT_LIVE_MODEL`、
`LANGBOT_ARTIFACT_LIVE_PROVIDER` 和 `LANGBOT_ARTIFACT_LIVE_BASE_URL` 注入
测试进程的环境。基础 URL 必须是获批的 HTTPS 端点，不含嵌入式凭据或查询参数。
不得回显这些值、将密钥写入 shell 历史或存入 CI。使用同一锁定的 checkout，运行：

```sh
SPACE__DISABLE_RELEASE_CHECK=true SPACE__DISABLE_MODELS_SERVICE=true \
SPACE__DISABLE_TELEMETRY=true SPACE__URL=http://127.0.0.1:9 CLOUD_SERVICE_URL=http://127.0.0.1:9 \
  uv run --no-sync pytest tests/manual/artifact_live_model.py -q -s --tb=short -rs
```

这使用真实 LiteLLM 请求器检查四次串行且相互独立的 LocalAgent 对话：
原生 PNG、原生 JPEG、文本 PDF 的文本提取，以及纯图像扫描件的原生输入。
测试工具要求附件工具调用完成且返回精确正文标记，才判定语义验证通过；
可识别的不支持模式及上游故障分别标记。仅提交负载并不能证明理解。

## 长时间运行规则

长时间任务应在存储及容量充足的一次性 Linux 主机上运行。每次运行使用不同的输出目录，等待清理结束后再归档证据。先进行短时及阶梯式运行，检查正确性与可持续吞吐量，再用四小时加速配置，在负载下验证重复过期和自主清理。生产 TTL 设置保持不变。

明确限制投放的文件数/字节数和实际存储的对象数/字节数，并设定最低磁盘剩余空间。包括大量短会话、部分具有旧引用的长会话和突发上传。正确性或授权失败、资源预算耗尽或无法继续采集所需证据时停止。负载停止后，验证 GC 能够追上积压，并且仍被引用的对象仍可使用。在等效负载及数据年龄下记录稳态资源样本。仅凭 SQLite 文件大小（或 PostgreSQL 分配大小）无法判断是否泄漏：还要检查活动数据、剩余/空闲页或复用情况，以及积压。

### 四小时加速回归

`Artifact accelerated soak` 工作流运行固定 SQLite/database 与
host Box 配置。它既非 PR 任务也非必需状态检查。工作流进入默认分支后，维护者可在该分支手动触发。
每天 UTC 03:43 的触发器仅在维护者设置仓库 Actions 变量
`ARTIFACT_ACCELERATED_SOAK_ENABLED=true` 时运行任务；禁用的计划不属于已执行测试。
无服务商凭据，也无新增自托管 runner。

此模式保持生产 TTL 不变，只将一次性数据库上属于测试的记录的 TTL 缩短至两分钟。
Core 的实际清理调度器每 20 秒运行一次，每五秒投放四个轮次，持续四小时的活动负载，
随后最多六分钟排空。活动引用必须在多次过期轮换期间保持正确，
而非仅在请求停止后才正确。每条 `turn` 和 `wave_timing` 日志记录分别记录单调时钟测量的业务 HTTP、字节/台账验证、释放/丢弃、TTL 更新和波次后采样的耗时（摘要中的 `wave_latency_seconds`、
`stage_latency_seconds` 和 `slowest_wave`），同时保持原有五秒波次阈值不变；测试工具还在排空前后验证同一 Workspace 多主体和跨 Workspace 的拒绝访问（`isolation_checks`），不干扰计时波次。
日志、摘要和必需的通过 JUnit 用例须一同保留。缩短的冒烟测试配置或加速测试通过，都不能证明原生 24 小时 TTL。
失败、缺失或持续时间不足的证据均不得称为通过。

### 复现运行

从精确且干净的候选版本 checkout 开始。在能够保留整个运行期间证据的持久文件系统上，将 `SOAK_HOME` 设为新目录。
fixture 自行启动并清理其服务；应在获批准主机上的持久任务监督器中运行，以免 shell 关闭终止任务。
短时、阶梯式和加速运行使用同一主机、checkout、后端及配置。

```bash
set -euo pipefail
umask 077
: "${SOAK_HOME:?set SOAK_HOME to a new persistent output directory}"
mkdir -p "$SOAK_HOME"
export SPACE__DISABLE_RELEASE_CHECK=true SPACE__DISABLE_MODELS_SERVICE=true
export SPACE__DISABLE_TELEMETRY=true LITELLM_LOCAL_MODEL_COST_MAP=True
export SPACE__URL=http://127.0.0.1:9 CLOUD_SERVICE_URL=http://127.0.0.1:9
export LANGBOT_ARTIFACT_SOAK=1 LANGBOT_NETWORK_PLUGIN_E2E=1
export LANGBOT_KEEP_RUNNER_E2E=1  # Keep owned process logs locally; review before sharing.
export LANGBOT_CORE_NETWORK_BACKEND=host LANGBOT_SOAK_LANE=sqlite-database
export LANGBOT_SOAK_PROFILE="$PWD/tools/profiles/artifact-soak.json"
case_node=tests/e2e/test_artifact_lifecycle_soak.py::test_artifact_mixed_soak
uv sync --dev --frozen

for mode in short staircase; do
    export LANGBOT_SOAK_MIXED_MODE="$mode"
    export LANGBOT_SOAK_EVIDENCE="$SOAK_HOME/$mode"
    mkdir -p "$LANGBOT_SOAK_EVIDENCE"
    uv run --no-sync pytest -s -q -rs -o xfail_strict=true "$case_node" \
        --junitxml="$LANGBOT_SOAK_EVIDENCE/results.xml" 2>&1 |
        tee "$LANGBOT_SOAK_EVIDENCE/pytest.log"
    test -s "$LANGBOT_SOAK_EVIDENCE/$LANGBOT_SOAK_LANE.mixed-$mode.summary.json"
done

# Review the staircase measurements before starting the four-hour run.
export LANGBOT_SOAK_MIXED_MODE=accelerated
export LANGBOT_SOAK_EVIDENCE="$SOAK_HOME/accelerated"
mkdir -p "$LANGBOT_SOAK_EVIDENCE"
uv run --no-sync pytest -q -rs -o xfail_strict=true "$case_node" \
    --junitxml="$LANGBOT_SOAK_EVIDENCE/results.xml" 2>&1 |
    tee "$LANGBOT_SOAK_EVIDENCE/pytest.log"
test -s "$LANGBOT_SOAK_EVIDENCE/$LANGBOT_SOAK_LANE.mixed-accelerated.summary.json"
```

纳入版本控制的[配置文件](../tools/profiles/artifact-soak.json)包含固定种子、
附件权重、长短会话混合控制参数、阶梯并行度及持续时间、加速 TTL/清理计时、
文件/对象/空间上限。在启动加速运行前审查阶梯式测量。
各阶段日志、摘要 JSON 和 JUnit 输出一同保留。
没有完整持续时间 PASS 摘要和观测到的调度器清理的加速运行是不完整的。
混合路径报告 fixture 来源的 HTTP 请求数；该计数并非 S3 API 请求量。
测试对象存储路径时，应另从一次性对象存储采集请求总数。若能提供，
PostgreSQL 等待/活动大小和独立 Box 遥测应与 SQLite 空闲页和嵌入式主机进程测量分开。

在 PostgreSQL 上重复运行时，使用 `LANGBOT_SOAK_LANE=postgres-database` 和
`LANGBOT_PERSISTENCE_POSTGRES_URL`，后者指向**一次性**服务，其测试角色可创建/删除测试数据库。
对于 `postgres-minio`，另设 `LANGBOT_PERSISTENCE_MINIO_ENDPOINT`、
`LANGBOT_PERSISTENCE_MINIO_ACCESS_KEY` 与 `LANGBOT_PERSISTENCE_MINIO_SECRET_KEY`，
指向 fixture 可创建/删除运行专属存储桶的一次性服务。
不得在命令或证据中传递凭据值。每个后端使用新的输出目录。

## 审查时应附上的证据

* 候选 checkout 的 SHA（而非仅分支名）；Core、仓库内或发布的 SDK、LocalAgent/其他 Runner 版本或摘要；操作系统、CPU/内存和存储类型；Runtime 与 Box 后端；Core 和 Runtime 的本地根目录分离情况；数据库与对象存储版本。记录实际观测到的 TTL/维护设置。
* 命令/配置、种子、预先声明的阈值、实际挂钟时间、预热/负载/排空阶段，会话/请求/文件计数和字节总数；按媒体类型与场景统计尝试及完成结果，包括 p50/p95/p99、错误和超时。标明哪些交互计数包含重试。
* Core/Runtime/Box CPU、RSS、FD 和进程/任务样本；数据库活动/已分配字节及可观测的等待；对象计数/字节数和存储请求总数；GC 轮次、符合清理资格的积压、最旧对象年龄及回收速率。提供负载后的排空达到运行预期的证据。无法采集的计数器应如实说明，不得以猜测替代。
* 链接 CI 尝试及范围内的 fixture/结果，再分别列出已通过、失败、不支持、跳过及未运行的测试。保留来自测试所有服务和日志的脱敏失败记录。不得附上数据库文件、真实消息、认证头、凭据或完整 Base64 负载。
