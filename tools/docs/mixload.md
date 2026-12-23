# 可配置 LangBot 混合负载（仅 QA）

此模式使用 Endurance 驱动器创建和清理可丢弃部署。
Daily 工作流还在 Docker 之外运行独立 OpenSandbox 矩阵。不要指向共享或生产 Workspace。
工作负载位于协议层，使用真实 Core、Plugin Runtime、LocalAgent、
SQLite 或 PostgreSQL 账本、HTTP Bot，以及确定性的本地模型/嵌入接口。

## 运行

安装检出版本的开发依赖，提供已有的 `lbctl` 可执行文件，
遵循仓库回归 CI 指南。先验证实际调度计划（不会启动任何服务）：

```bash
uv run --no-sync python -m tools.runners.profiled_mixload \
  --profile tools/profiles/mixload-smoke.json
uv run --no-sync python -m tools.runners.regression_ci --suite endurance \
  --mixload-profile tools/profiles/mixload-smoke.json --plugins plugins \
  --lbctl /path/to/lbctl --output .qa/mixload-smoke-001
```

### GitHub Actions 上的 OpenSandbox

选择 **Daily Endurance → Run workflow → opensandbox_only**。
两项任务分别使用独立 Ubuntu VM，每个 VM 上的 OpenSandbox 服务器仅绑定环回地址。
短运行在 SQLite 和 PostgreSQL 上使用 `mixload-smoke.json`。
SQLite 任务还检查离线文件投递、Workspace 恢复、托管暂停与恢复、
使用测试接收器的计量及重启清理。无需托管 Provider 账户或真实模型凭据。

定时运行及使用 `extended_load` 的分派与 Docker 使用相同的 `nightly-pressure.json` 阶段，
包括 900 秒压力阶段。完整 Daily 将未启用跟踪的压力证据与先前同数据库及 Box 后端的定时运行比较。
没有此前 OpenSandbox 制品的首次运行仅采集证据。独立运行跳过跨运行比较。
使用 `perf_trace` 进行诊断。

在隔离 Linux Docker runner 上本地复现时，使用 `uv sync --dev --frozen --extra opensandbox` 安装。
按[工作流](../../.github/workflows/opensandbox-mixload.yml)配置
`LANGBOT_OPENSANDBOX_URL=http://127.0.0.1:<port>`、
`LANGBOT_OPENSANDBOX_API_KEY_FILE`（绝对路径）、`LANGBOT_OPENSANDBOX_IMAGE`
及 `LANGBOT_OPENSANDBOX_EGRESS_MODE=dns+nft`。
在上述两个命令后追加 `--box-backend opensandbox`。
运行器为其唯一 Box 实例采样工作负载容器。
`opensandbox.json` 中的 Provider 计时覆盖预热和预设命令延迟。
HTTP P95 及吞吐量仅使用实测请求。

### Host 夹具

要在无 Docker 的可丢弃 Linux 执行器上使用相同运行器及真实 **Host Box**，
使用 `--box-backend host --plugin-wheelhouse /path/to/wheels` 加 `--plugins plugins`。
wheelhouse 必须依据固定版本的插件依赖需求预先获取。
Host Box 仅适用于可信本地夹具；它不是沙箱、Docker 覆盖或安全边界。
混合负载配置不包含真实模型/平台凭据、外部端点或 shell 命令。
每次运行使用新的输出目录。

| 配置 | 计划活跃负载 | 目的 |
|---|---:|---|
| `profiles/mixload-smoke.json` | 44 秒混合 + 36 秒仅聊天 | 证明所有场景回执；证明禁用场景不在第二阶段运行 |
| `profiles/mixload-pressure.json` | 1.5 RPS 运行 120 秒 + 3 RPS 运行 240 秒 | 比较正常和较重需求，每阶段后设独立冷却期 |
| `profiles/mixload-soak-4h.json` | 1.5 RPS 运行 14,400 秒 | 持续混合负载；此**非** Artifact 加速 TTL/GC 工作流 |

仅通过配置对已知场景进行自定义：使用 `include` 和 `exclude` 选择场景族，
全局整数 `weights`，以及可选的每阶段 `weights`（零代表该阶段禁用某场景族）。
配置 `duration_seconds`、`rps`、`workers`、`groups`、`members_per_group` 及 `cooldown_seconds`。
`max_requests` 限制的是*施加槽位*，而非已完成请求或重试。
`min_delivery_ratio` 可使遗漏准入导致阶段失败；刻意饱和以测量损失时省略。
`seed` 可重复地排列每阶段加权场景族，而不是部署 ID 或运行时计时。
群组数量必须为启用权重总和的倍数，计划槽位充足，使每群至少两轮。
每个群固定于一个场景；群组在阶段边界新建、在单个阶段内保持持久，
重新加权后不会无声复用另一场景的历史。

针对 Box 诊断，将可选顶层 `box_workload` 设置为以下之一：
`overlap`（历史一秒等待）、`noop`（小型读写）、`cpu`（固定 SHA-256 迭代），
或 `io`（固定 64 KiB 写入/读取）。
默认 `overlap` 以保持兼容。比较相同后端及阶段结构。
`cpu` 工作负载记录固定迭代数而非固定挂钟时间目标，
故比较不同机器时使用资源样本及实际执行时间。

## 业务回执

- `chat`：带签名 HTTP Bot → LocalAgent → 其模型流；每群轮换发言成员，
  验证连续轮次、此前群聊历史、最终回复标记及恰好一条匹配的终态 RunLedger 记录。
- `rag_chat`：相同外部轮次流水线，经过 LangRAG、由 GeneralParsers 解析的预索引夹具及确定性嵌入；
  当前 Provider 输入必须含检索到的标准文档文本，而非回显问题或会话历史中的标记。
- `box`：两次真实工具调用在实际选定 Box 后端写入/读取夹具；
  每群具有独立、可复用的 Box 标识（Docker 或 OpenSandbox 客户机主机名，或 Host Runtime 会话 ID）。
  Host 不提供 Docker 容器证据。
- `media_chat`：通过群组接口传入签名 PNG，并进行真实原生输入附件工具读取；
  模型接收器检查原始图片字节。这是图片输入，不是出站文件投递或外部 SSE。

可选**有限配套测试**不属于实测持续事务组合：
使用同一控制器和 `--suite state`，覆盖 RAG 替换/删除及真实 Runtime/Core 重启后的监控回读；
使用 `--suite api
--api-seed N` 覆盖代表性配置/管理链；使用 `--suite smoke` 覆盖当前设置支持的常规 HTTP/回调/文件/Box 检查。
来自有限配套测试的证据绝不能算作持续负载覆盖。
独立 Plugin Runtime/Box Runtime、本地 Provider 桩及实际账本检查仍不代表真实 IM 供应商投递、
推理质量或生产容量基准。

## 解读结果

在单调绝对时间槽，调度计划向下一群的指定场景施加工作。
有界 worker 和串行会话可能使迟到或忙碌的槽位**未获准入**，绝不重放或无声计为成功。
可能已处理但丢失响应的结果为**未知**，不重试。
检查 `gate/suite/<phase>/summary.json` 的施加/准入/遗漏数量、状态、P50/P95/P99、
队列尾部、逐用例计数、成功 HTTP 并发量及终态账本结清；
`gate/mixed.json` 是额外的线路和账本判定。
`gate/suite/workload.json` 记录应用的结构及检出版本本地判定器摘要。
配置的投递下限独立于应用正确性。
本地速率值反映夹具和机器条件；仅比较相同后端及工作负载。

新的重复事务属于仓库维护的目录，具有外部刺激及独立 Provider/账本/副作用判定器。
JSON 可以选择及调节它们，但不能添加任意 URL、模型载荷、shell 命令或凭据。
重启/清理和配置变更应留在独立有限契约中，直至确保重放安全及隔离。

### 带持久会话记忆的可选插件混合负载

`tools/profiles/mixload-plugins-smoke.json` 显式启用额外的 `memory_chat` 场景族。
旧四场景族配置不变。使用可丢弃的 Chroma 支持的测试实例，并在此通道显式安装随附的 LongTermMemory 夹具：

```sh
.venv/bin/python -m tools.runners.regression_ci \
  --suite endurance --mixload-profile tools/profiles/mixload-plugins-smoke.json \
  --box-backend host --plugin-wheelhouse /path/to/offline-wheels \
  --plugins plugins --extra-plugins KnowledgeEngine/LongTermMemory \
  --lbctl /path/to/lbctl --output /path/to/new-test-output
```

LocalAgent 驱动全部五种场景族。LangRAG 通过 GeneralParsers 在设置期间解析的文档回答；
这是检索工作负载，而非并发解析器性能。
记忆流水线绑定自身 LongTermMemory 知识库，并显式将发现范围限定为 LocalAgent 和 LongTermMemory。
第一轮写入并回忆合成的群组专属 episode；后续轮次回忆原始 episode 而不重写。
Mock 验证当前轮实际工具结果，独立验证器复查线路阶段和 Core RunLedger，
且各群只能返回自己的回执。不要从此预设推断真实模型质量、记忆整合质量或解析器吞吐量。

专项检查保持独立：记忆纠正/过期/删除及 Runtime 重载、GeneralParsers 格式及降级用例、
AgenticRAG 工具检索，以及 EssentialCommands、GroupChatSummary 或外部 PowerContext 等其他有状态插件。
在安装 Manifest 中添加插件不等于业务证据。
