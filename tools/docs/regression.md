# 后端回归测试运行手册

在 Linux 测试主机的仓库根目录运行这些命令。测试工具布局及按测试类型划分的命令见 [LangBot 质量工具](../README.md)。检查选择及证据要求见 [CI 层级](../../dev-docs/CROSS_COMPONENT_TESTING.md#ci-tiers-and-evidence)。

## 诊断缓慢的混合请求

在手动 Daily Endurance 运行中启用 **perf_trace**，或在本地 Endurance 命令中添加 `--perf-trace`。定时运行保留之前的设置。从默认负载配置和新的输出目录开始。

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite endurance --perf-trace \
  --lbctl "$LBCTL_BIN" --plugins plugins --output .qa/trace-run
uv run --no-sync python -m tools.runners.regression_report perf .qa/trace-run
```

第一条命令在服务停止时生成报告。第二条命令从本地原始 span 重建报告。工作流上传 `mixed/run/perf/` 中派生的文件。原始 span 保留在测试主机。

`rpc.receive_queue` 覆盖从首个 WebSocket 帧到达接收器到读取器取到该帧的区间。不含到达前空闲时间及之后的解码时间。它适用于与有效 trace 或 Run 关联的已追踪 WebSocket 消息。
`rpc.decode` 含等待解码器的时间。对于已接受请求，`rpc.dispatch_wait` 测量从调度 action 至任务首轮运行的时间。`rpc.request_validate` 随后覆盖请求模型与入站上下文检查，包括任何执行器等待。`rpc.server` 在这些检查之后开始。按进程、Run、方向、RPC 哈希及时间窗口联结接收器 span。将截断调用排除在全程耗时分解之外，单独报告超时及配对覆盖率。
`rpc.encode` 含执行器等待或内联路径的调度让出。嵌套的 `rpc.encode_inline` 仅测量有界 Core 回复的序列化。匹配其父 span 以统计内联回复。不要将其时间加至外层编码 span。
`loop.ready_sample` 测量在账本读取开始时入队的回调等待事件循环轮次的时长。这是调度样本，与读取时间重叠，不能加到 SQL 时间或用于估计全部挂起时间。

* `summary.md` 及 `summary.json` 按阶段与场景分组度量。失败请求与无 Run 请求是单独且重叠的计数。有任何窗口内 span 的每次成功且计时的 Run 均计为已匹配。比较时间前检查首增量覆盖率、角色覆盖率及数据丢失标记。各 `phases[].gc` 比较与 Core 完整回收重叠及不重叠的 LocalAgent 取消检查。比较两组**每次检查的超时次数**及检查 P99。耗时长的检查更可能与暂停重叠，因此仅凭重叠无法确定超时原因。
  阶段从成功且计时的 Run 首次分发持续到最后响应。每个 Core `gc.pause`（`gen2` 或 `maintenance`）仅计一次，即使跨并发请求。一项检查即使跨多次暂停也只计一次。端点相接不算重叠。每项超时与同一 Run 中的父 `agent.cancel_poll` 配对。其检查在记录超时时结束，不含随后的 RPC 取消及清理。
  仅被一个 Core 进程的 `gc.coverage` 完整覆盖的检查进入两组。覆盖率部分缺失时，阶段总量未知，各组仅使用已覆盖检查。缺失覆盖、丢失记录及缺失检查均可能使两组未知（`null`）。比较前检查未覆盖请求、检查及超时数量以及无任何已观察检查的 Run 数。GC 覆盖率不改变 HTTP 结果或首增量完整性。
  即使没有追踪，Core 健康快照仍在 `resources.gc.process.gen0`、`gen1` 及 `gen2` 公开按代际划分的次数、回收对象及耗时。这些计数包含显式回收。原顶层 GC 计数仍只描述 Core 维护。追踪将维护回收记录一次，为 `maintenance`。其他第 2 代回收包含解释器触发及外部请求的 GC。
* `runs.jsonl` 对每个带 Run 的成功请求，将各操作保存为 `[calls, covered_ms]`。`first_delta_ms` 测量从分发至 Core 收到首次 `message.delta`。除非 Core 准备发生在调用之前、调用中含 LocalAgent 组装及随后首个模型增量且皆在 HTTP 窗口内，否则为 null。同步端点等待完整回复。首增量百分位仅包括完整时间线。
  调用 P95 采用单次调用。覆盖 P95 使用含该操作的每个 HTTP 窗口中**相同**操作区间的并集。父子耗时相互重叠，并发任务也如此。绝不要将这些行相加或将独立百分位相减。
* `waterfall.json` 包含各组实际最近秩 HTTP P95 请求。偏移从账本设置后的分发开始。保留负偏移及响应之后的工作。未采样的 P95 请求时间线为空。仅比较同一主机上的时钟。完全在窗口外的 span 排除在延迟及覆盖率之外。终结写入计数包含响应后的工作。通过进程及 span ID 跟踪父链接。用方向、Run 及时间窗口配对 RPC 哈希。

当没有已测量运行、成功请求缺少完整首增量时间线、记录无效或记录器报告 span 丢失时，`perf` 报告命令以 1 退出。因此采样或不含 LocalAgent 标记的 Runner 可产生部分报告。早于此覆盖率检查的已存报告不能证明完整性。此诊断退出状态不改变原回归门槛。

用时间线分离流水线排队与槽位等待、Runner 准备、消息持久化、首个流式增量、LocalAgent 模型及工具轮次、Box 后端执行。模型轮次包含流消费。后台取消轮询与有用工作重叠。单独检查边界轮询。
客户端测量 RPC 编码、发送及响应等待。服务端区间在验证后开始，包括响应投递。流式生命周期包含消费者时间。数据库 SQL 测量驱动耗时及调度。单独测量数据库 CPU。范围连接时间可能包含重连及 ping。提交与 SQL 可能与连接占用时间重叠。终结监控重试是独立尝试。

### 采集边界

SDK 使用现有日志 trace、Run 及 RPC 序列标识符，写入前对其计算哈希。序列号在连接内本地有效。报告优先使用显式 Run，仅将未标记 span 分配给只有一个已知 Run 的 trace。共享连接器 trace 可能留下未归属帧。本地 span 父节点跟随当前任务，不改变线协议。
这些文件包含计时及操作标签。消息正文、SQL 文本、参数及异常消息均排除。将输出视为私有诊断数据。

独立诊断时，在各服务启动前将 `LANGBOT_PERF_DIR` 设置为私有唯一目录。正常运行时保持未设置。`LANGBOT_PERF_ROLE` 接受 `core`、`runtime`、`plugin` 或 `box`。仅显式可信的直接开发工作进程应向 Runtime 提供单独 `LANGBOT_PERF_WORKER_DIR`。测试框架为内置源码夹具提供此目录。隔离工作进程保留现有环境。使用仓库内 SDK 保证跨进程覆盖。

默认记录器采样每个日志 trace。`LANGBOT_PERF_SAMPLE_EVERY=N` 使用哈希约每 N 个 trace 选择一个。带独立 trace ID 的反向 RPC 可能覆盖不全。`LANGBOT_PERF_MAX_SPANS` 默认每进程 500,000 行。缓冲区满或达到限制时发出不完整标记。进程突然退出或文件系统失败亦可能丢失数据。在相同修订版本下比较关闭及开启记录以量化开销。吞吐决策使用无插桩运行。

## 独立诊断及模拟模型

Daily、API 及持久化作业随服务日志附加 `log-anomalies.md` 与 `log-anomalies.json`。发现属于信息提示，不是门槛失败。重放产物：

```bash
uv run python -m tools.runners.log_scan --input daily/{core,runtime,box,services}.log \
  --allowlist tools/log_scan_allowlist.yaml --output report
```

传入 `--baseline previous1 previous2`，指向包含相同负载早期 JSON 报告的目录，以检查警告增长。没有基线时允许列表限制仍然适用。仅重放 WARN 时，用 `--input 'data/logs/*.log.wf'` 取代完整日志，避免重复计数。

对运行中实例单个文件的逐行发现，选择时间窗口并输出 JSON。此报告模式只要能扫描输入即成功退出。门槛退出码使用基于允许列表的命令并带 `--strict`。

```sh
uv run --no-sync python -m tools.runners.log_scan --input data/logs/langbot-EXAMPLE.log \
  --findings-json --since 2026-12-02T09:00:00+08:00
```

检查现有 Core 实例的公开 `/healthz` 及 `/api/v1/system/info` 响应契约及各端点 p95 延迟：

```sh
uv run --no-sync python -m tools.runners.control_plane_probe --backend-url "$LANGBOT_BACKEND_URL"
```

JSON 报告包含样本错误及各端点 p95 预算。响应契约违反或预算突破时命令以非零退出。

从仓库根目录运行模块入口：

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite smoke --lbctl /path/to/lbctl --plugins plugins --output .qa/smoke
uv run --no-sync python -m tools.runners.regression_job validate --profile tools/profiles/job.json
uv run --no-sync python -m tools.runners.regression_suite validate --profile tools/profiles/groups.json
```

比较两个已采集的 186 黄金基线目录，无需重新运行负载：

```sh
uv run --no-sync python -m tools.runners.baseline_compare BEFORE AFTER \
  --output baseline-comparison.md
```

命令接受平铺布局（`gate/`、`core-cold-startup-memory.json`、`gc-baseline-*.json`），或标准 186 黄金基线根目录/`artifacts/` 布局（按确定性顺序回退至 `artifacts/mixload-pressure/gate`、`mixload-pressure/gate`、`artifacts/core-cold-start/core-cold-startup-memory.json`、`core-cold-start/core-cold-startup-memory.json` 及 `artifacts/gc-baseline-*.json`）。读取 `gate/mixed.json`、`gate/gate.json`、`gate/run-manifest.json`、`gate/suite/summary.json`、各阶段 `gate/suite/<phase>/summary.json`、`gate/resources.jsonl`、`gc-baseline-*.json` 及 `core-cold-startup-memory.json`（优先 `steady_state.core`，其次 `first_ready.core`，最后回退至旧版平铺键）。默认 `BEFORE` 及 `AFTER` 两侧均要求三个核心部分（`mixload`、`cold`、`gc`）；缺少任何必需部分返回 `INCOMPLETE`（退出码 `1`）。传入 `--sections`（例如 `--sections gc` 或 `--sections mixload,gc`）显式运行部分比较。按阶段名对齐阶段投递及吞吐，按阶段与用例对齐延迟，按进程名称对齐资源峰值。输出并可选写入含 `PASS`、`REGRESSION` 或 `INCOMPLETE` 的 Markdown 摘要。缺失产物保持 `MISSING`，绝不解释为零。默认允许 10% 投递率下降、P95 增长、吞吐下降、RSS 增长、冷启动 PSS 增长及 CPU 增长，以及 15% GC 扫描增长。使用 `--delivery-drop`、`--p95-increase`、`--throughput-drop`、`--rss-increase`、`--pss-increase`、`--cpu-increase` 或 `--gc-scan-increase` 覆盖。非 `PASS` 判定返回非零退出码。

使用 Python 3.11+ 运行确定性 OpenAI Chat Completions 端点，无需 API 凭据或第三方依赖：

```sh
python3 -m tools.runners.mock_llm --port 18080 --record /tmp/langbot-mock-requests.jsonl
```

在 LangBot 创建 `openai-chat-completions` 供应商，基础 URL 为 `http://127.0.0.1:18080/v1`，API key 为任意仅测试使用的值。使用 `GET /v1/models` 中的模型。Core 与此工具运行在同一主机时回环地址可用；容器须使用其自身网络可达的地址。

| 模型 | 行为 |
| --- | --- |
| `mock-chat` | 返回 `LANGBOT_CHAT_OK`，包括 SSE 流式传输 |
| `mock-rag` | 要求模型输入中含黄金文档哨兵，随后返回 `LANGBOT_RAG_OK` |
| `mock-embedding` | 从 `/v1/embeddings` 返回确定性归一化 token 哈希向量 |
| `mock-box` | 两次调用 `exec` 写入/读取 `/workspace/mock-llm.txt`，随后返回 `LANGBOT_BOX_OK` |
| `mock-401`、`mock-429`、`mock-503` | 返回选定 HTTP 失败 |
| `mock-slow` | 响应延迟两秒 |
| `mock-slow-stream` | 每个 SSE 分块延迟 0.2 秒 |

`mock-rag` 要求提交消息中有 `aurora-parser-rag-9137`。[黄金 HTML 夹具](../../skills/skills/langbot-testing/fixtures/rag/parser-golden.html)包含该标记；将它检索至模型上下文，不要在用户问题中包含它。

对于 `mock-box`，在 Runner 启用 Box，公开原生 `exec` 工具。每个工具结果在返回下一步前必须包含 `LANGBOT_BOX_SENTINEL`。
工具调用 ID 与分片流式参数使用正常 OpenAI 协议。场景进度来自各请求的当前对话轮次，因此并发会话及重试不消费共享脚本计数器。
带标签群聊流量额外要求模型输入中含上一用户轮次及助手确认，并拒绝其他群的历史。最终响应携带每轮确认，由流量驱动器检查。

用 `--scenarios path/to/scenarios.json` 添加固定响应/工具序列，以 `fixtures/mock_llm_scenarios.json` 为示例。`expect_tool_output` 检查先前工具结果中的子字符串；`expect_prompt` 检查提交的消息。
服务端返回工具调用；绝不执行其中命令。请求记录含提示词、工具结果、响应、状态及断开连接，不含 HTTP 请求头。仅使用测试数据。

对于智能体及浏览器 QA，加载 LocalAgent 夹具以公开夹具模型与运行时控制：

```sh
python3 -m tools.runners.mock_llm --e2e-fixture tools/fixtures/mock_llm/e2e_local_agent.json
```

默认在空闲端口启动，并以 JSON 输出供应商 URL。传入 `--state-file` 保存启动记录。`lbs` 使用 `/__qa/config` 及 `/__qa/reset` 提供故障控制及请求时间证据。

在 Linux 测试主机运行重点 HTTP 检查：

```sh
python3 -m unittest discover -s tools/tests -p test_mock_llm.py -v
```

这些检查验证模拟服务。LangBot 回归还必须验证真实工具输出及检索文档 ID/内容。Token 用量是合成的，该端点不评估回答质量或嵌入模型。

`mock-embedding` 接受字符串/批量输入、浮点/base64 编码及可选维度（默认 384）。测试嵌入协议及 RAG 管道；token 哈希不能证明语义检索质量。

## GC 基线

`runners/gc_baseline.py` 测量 GC 压力，使性能主张可重新运行验证而非仅凭信任。报告 GC 跟踪对象数、全代扫描成本、主要跟踪类型及函数模块，以及通过 `gc.freeze()` 归因于已存在堆的扫描成本占比。阶段间仅保留标量；持有引用会改变所测量计数器。

```sh
uv run --no-sync python -m tools.runners.gc_baseline measure --profile load-complete --samples 5 --json > before.json
uv run --no-sync python -m tools.runners.gc_baseline compare before.json after.json
```

`--profile` 从 `profiles/gc-baseline.json` 加载命名模块集，`--load` 添加单个模块（可重复）。两者均无时只看到解释器基础代码。配置档相差一个数量级：`bare` 约 10k、`core` 约 240k、`load-complete` 约 730k（Linux/3.12）；因此任何数字旁注明配置档，不将 `core` 运行与 #2852 中约 1.04M 的数字比较。
`--saveall` 另外列出不可达对象类型，但会改变收集器行为，因此时间单独报告；新导入且无循环的堆在此报告零是正常的。

在同一主机比较两个输出，不以单次运行作为门槛：RSS、CPU 及机器因主机而异；配置档、预加载模块或平台不同时 `compare` 发出警告。该工具测量受控离线堆扫描，而不是真实请求窗口内自然 GC 频率（真实流量下的 `gc.callbacks`）；`gc.freeze()` 仅诊断使用（不是生产设置）。GC 暂停也不是唯一延迟来源；与请求重叠不能证明该请求的耗时来自 GC。

## 正常流量及资源采集

`runners/regression_traffic.py` 以选定速率执行正常 `lbctl` 用例的 JSON 列表。每个用例具有名称、CLI 参数及预期响应子字符串：

```json
[{"name":"chat","args":["pipeline","run","PIPELINE_UUID","--message","Hello"],"expect":"LANGBOT_CHAT_OK"}]
```

准备绑定工作区的 CLI 上下文及其 API key 环境变量，然后在 Linux 测试主机运行：

```sh
python3 -m tools.runners.regression_traffic \
  --lbctl /path/to/lbctl --config /path/to/lbctl.yaml \
  --cases /path/to/cases.json --output /path/to/new-results-directory \
  --duration 600 --rps 2 --workers 4 --cooldown 30 \
  --pid core=CORE_PID --pid mock=MOCK_PID \
  --health core=http://127.0.0.1:5300/healthz \
  --health mock=http://127.0.0.1:18080/healthz
```

添加 `--container CONTAINER_ID` 获取 Docker CPU/内存/PID 统计。执行账户必须有能力检查选定进程树及 Docker 守护进程。
流量与 Cloud 浸泡测试共享 `base/observations.py` 中的进程及端点探针。流量采集不要求 cgroup v2。PID 资源总计包含后代进程，故选择互不重叠的进程树。

结果目录包含 `requests.jsonl`、`resources.jsonl`、`progress.json` 及 `summary.json`。请求速率为目标：四个工作线程限制并发，慢请求降低实际速率。未知结果的请求记录但不重试。命令返回错误或缺少预期响应时业务检查失败。健康/资源采集失败也使运行失败。API key 值从记录的 CLI 输出脱敏。

`--max-requests 96` 使 `--duration` 成为全部 96 个请求的完成预算，包括启用的逐请求账本验证。缺失、失败或迟到请求使运行失败；进行中请求排空但不重试。此后冷却及最终账本收尾仍运行并保留检查。
`request_limit` 记录限制；`planned_requests` 与 `delivery_ratio` 使用该固定计数。省略选项保留基于时间的负载。

延迟百分位含完整 CLI 调用，仅使用成功请求。实际请求速率为 `requests / load_elapsed_seconds`。
`health_samples` 统计采样轮次；`health_failures` 统计存在任一健康探针或进程/容器资源读取失败的轮次。

## 固定到达负载及容量探索

负载阶段可设置 `arrival_mode: "open-loop"` 及正数 `queue_capacity`（默认 128）。整个 `duration_seconds` 内到达遵循固定调度，即使响应变慢也一样。有界客户端队列保留等待到达；工作线程仍限制进行中请求，各群组仍每次执行一轮。当发送方必须在负载窗口之后排空所有已计划到达时，使用 `drain_all: true`、`queue_capacity: 0` 及最多 256 的 `sender_workers` 值。摘要记录发送工作线程、队列模式及排空设置，使该模式可以区分发送方准入与服务失败。省略 `arrival_mode` 保留已有节奏控制行为。
`max_requests` 仅在节奏控制模式可用。

每次计划到达在 `arrivals.jsonl` 中记录 `arrival_id`、计划时间及最终结果。摘要对账计划到达与已分发、丢弃、过期及阻止到达。客户端队列满时显式丢弃到达。负载截止时间使等待到达过期，仅排空已分发请求。某群组失败会阻止后续到达，因为其对话历史不确定。每次未分发到达均使运行失败，包括 `performance_mode` 为 `observe` 时。

`requests.jsonl` 包含实际请求及其调度、分发与完成时间。每个用例报告全部已分发结果（包括账本验证）的 `arrival_p95_seconds`，以及现有成功响应时间百分位。`max_arrival_p95_seconds` 为开环阶段设置每用例阈值。将到达计数及失败与延迟一并检查；百分位样本排除从未到达服务的到达项。

客户端队列及 Core/Box 健康队列有独立观察。工作线程限制及串行化群组可约束分发。容量结果必须声明这些限制、负载组合、模拟延迟及宿主资源包络。饱和运行仍是该测试配置的失败证据。后续低速率阶段验证服务队列及资源是否恢复。

使用源码栈入口及已提交的负载覆盖：

```sh
uv run --no-sync python -m tools.runners.regression_ci \
  --suite endurance --plugins plugins --lbctl /path/to/lbctl \
  --load-profile tools/profiles/arrival-ramp.json --budget-seconds 900 \
  --output .qa/arrival-ramp-001

uv run --no-sync python -m tools.runners.regression_ci \
  --suite endurance --plugins plugins --lbctl /path/to/lbctl \
  --load-profile tools/profiles/arrival-soak.json --budget-seconds 1200 \
  --output .qa/arrival-soak-001
```

`--load-profile` 接受 `phases`、`thresholds`、`resource_limits`、`performance_mode` 及 `box_command_delay_seconds`，在创建服务前验证。Box 命令延迟必须有限且非负，默认每条命令一秒。现有聊天/Box/RAG 资源、插件安装、运行账本验证及独立混合证据检查仍属于源码栈运行。`--budget-seconds` 限制准备后执行时间。两种选项均适用于 `--suite endurance`。
阶梯负载使用每秒 0.8、4 及 0.8 的汇总到达；浸泡测试以每秒 0.8 次到达运行 15 分钟，每条 Box 命令延迟四秒，因此不同 Box 在该到达速率下并发执行。负载指纹包含实际生成的模拟场景文件。其延迟限制为探索性测试设置，需要按测量负载校准。保留源码栈运行器现有 Docker 守护进程前提。

<a id="configured-regression-suites"></a>

## 已配置回归套件

[`runners/regression_suite.py`](../runners/regression_suite.py) 将 JSON 配置档转为可重复的资源准备、流量、观察、判定及清理序列。持续群聊从 [`profiles/groups.json`](../profiles/groups.json) 开始。较早的 [`normal.json`](../profiles/normal.json) 配置档保留独立 CLI 请求；仅并行 CLI 工作线程无法模拟持久群组。

使用专用 QA 工作区。首先通过 `lbctl install` 或源码部署供应实例，启用 Docker Box，启动模拟及嵌入后端，并准备绑定工作区的 `lbctl` 配置。设置配置档中的 CLI 配置路径、后端 URL 及三个插件归档路径。示例嵌入端点必须提供 `all-MiniLM-L6-v2`；模拟服务仅提供生成。相对路径以配置档目录解析，因此移动它时需调整路径。

在 Linux 测试主机运行：

```sh
python3 -m tools.runners.regression_suite validate --profile tools/profiles/groups.json
python3 -m tools.runners.regression_suite run \
  --profile tools/profiles/groups.json --output .qa/regression/run-001
```

`validate` 不联系实例，检查配置档语法及引用。`run` 输出目录必须为新目录。CLI 选项 `--duration`、`--rps` 及 `--workers` 覆盖每个阶段对应值。无需额外 Python 依赖。

负载阶段可将 `max_requests` 设置为正整数。其完成预算语义与 `regression_traffic --max-requests` 相同；否则阶段保持基于时间的行为。

配置档控制：

- `plugins`：本地归档或 GitHub/市场请求文件，使用 `lbctl plugin install ... --wait` 安装。
- `resources`：供应商、模型、知识库、文档摄入、流水线及机器人，按依赖顺序创建。`${resource_id}` 指先前创建返回的 UUID；`${workspace_uuid}` 为当前工作区。流水线配置补丁与实际服务端默认值合并。独立 CLI 用例可使用 `vars` 提供的现有资源；群组模式创建自己的签名 HTTP 机器人。
- `cases`：CLI 参数数组或 `http_group` 设置及预期业务文本。整数 `weight` 值设置组合；`2/1/1/1` 表示 `40/20/20/20`。可选 `body` 对象成为用例请求文件。所有工作线程共享加权序列。
- `phases`：每阶段有名称、持续时间、目标 RPS、工作线程限制及可选冷却。多个阶段提供阶梯负载。结束时排空进行中请求；并发限制可能降低实际 RPS。
- `observe`：健康 URL、宿主 PID、PID 文件及 Docker 容器名称/ID。为不相交进程树设置 PID，避免重复统计后代进程。`box_data_root` 在每次采样发现挂载于该部署数据目录下的 Box 容器，包括新群发言时创建的沙箱。完整 Job 自动设置此项；在现有实例上采样动态 Docker 沙箱时，将其设置为实例 Box 数据目录。
- `thresholds`：实际/目标 RPS 最小比率及每用例最大 P95 秒数，另加现有业务及健康/资源检查。示例限制为初始验收设置，不是已确立的产品 SLO。
- `cleanup`：`on-success`（默认）、`always` 或 `never`。仅按逆序删除此运行创建的已记录资源。插件及现有实例保留安装。失败/未知结果的创建不自动重试；创建结果未知时检查实例。

失败运行默认保留资源。检查之后使用相同配置档及凭据清理：

```sh
python3 -m tools.runners.regression_suite cleanup \
  --profile tools/profiles/groups.json --output .qa/regression/run-001
```

清理对照 `owned.json` 检查工作区，并在部分失败后记录剩余项。保留 `owned.json` 直至清理完成。各运行还含 `profile.json`、已解析 `resources.json` 及每阶段一个目录，包含原始请求/资源记录。根 `summary.json` 包含目标/实际 RPS、阶段结果、阈值失败及最终判定。

`runners/regression_suite.py` 入口复用现有实例及后端进程。使用下文完整生命周期 Job 管理部署、凭据及后端。独立 `normal.json` 用例使用新会话 CLI 入口。群组流量改用签名 HTTP 机器人适配器，见下文。真实 IM 适配器验收及资源泄漏判定需要独立场景。Linux 上验证套件管道：

```sh
python3 -m unittest discover -s tools/tests -p test_regression_suite.py -v
```

### 持久群组流量

群组配置档创建三个 HTTP 机器人，分别路由到聊天、Box 及 RAG 流水线。它们的签名 `/bots/<uuid>/sync` 入口产生真实 `GroupMessage` 事件并使用 Core 会话管理器。四个群组遵循 `2/1/1` 用例分配；成员在每群内轮流发言。相同成员 ID 出现在不同群中，以验证群组隔离。Box 会话选择使用群 launcher ID。

每个群组阶段中，`groups` 选择稳定会话数量，`members_per_group` 选择轮换成员身份。`rps` 仍为汇总目标，因此某群目标发言间隔为 `groups / rps` 秒。`workers` 独立于群数量限制进行中请求总数。例如，8 群在 4 RPS 下目标为每群每两秒一条消息。
Suite 与 Job 均接受 `--groups` 及 `--members-per-group` 覆盖。群数量须覆盖完整加权用例序列（样例为 4）。

每群同一时间仅一个进行中请求。失败或未知结果停止该群而不重试，其他群继续。每个选定群总计须完成至少两轮，该阶段才通过。模拟模型检查先前用户消息及助手确认是否在实际模型输入中保留，包括换另一位成员发言的情况。跨群标记使判定失败。正常 Box/工具输出及 RAG 上下文检查仍适用。

`group-state.json` 跨阶段携带群 ID、轮次号及确认；后续阶段添加群时既有群保留自己的对话。拒绝变更用例或由中断留下的进行中状态。不要清除此标记以盲目恢复：上一轮结果未知时检查运行并使用新输出目录。各阶段摘要含群级轮次计数及成员 ID，以及用例延迟与健康数据。

Suite 生成 HTTP 机器人签名密钥，通过 `LANGBOT_QA_GROUP_SECRET` 传递。含凭据的资源请求体存于 `.private/`；不要分享该目录。用例指定带 `url`、`secret_env` 及 `message` 的 `http_group`，而非 CLI `args`。Core 无需代码变更。`/sync` 响应合并流式各部分：这测试多轮群组处理，而非真实 IM 投递或回调流式顺序。
每个所选群还必须在每个阶段收到流量。群组延迟测量签名 HTTP 请求直至完成回复；独立 CLI 延迟含 CLI 启动。仅在相同流量模式下比较结果。

`lbctl` v0.3 在创建成功后可能报告机器人验证失败，因为其安全投影省略事件绑定。Suite 在读取完整 Core Bot API 前记录返回的机器人 UUID，读取时使用 `lbctl whoami` 确认的端点、工作区与环境凭据。随后在负载前通过签名预热轮次检查脱敏签名密钥及有效路由。创建不重试。

## 完整生命周期 Job

[`runners/regression_job.py`](../runners/regression_job.py) 管理部署及套件。使用 [`profiles/job.json`](../profiles/job.json) 锁定 Core Release，并选择套件及插件输入目录。Job 运行以下链路：

1. `lbctl install --profile all` 在运行目录中创建全新部署。
2. Compose 覆盖在部署私有网络启动模拟后端，并注入生成的仅测试 API key。Job 绑定自己的 CLI 上下文。
3. 套件安装插件、创建资源及摄入文档。每个用例在测量流量开始前运行一次预热。
4. 已配置负载阶段运行，进行健康、进程树及容器采样。
5. 保留服务日志尾部及原始请求/资源记录。成功 Job 停止部署，仅移除挂载于自身数据根下的沙箱，使用 `lbctl uninstall --purge-data` 回收部署。

生成及嵌入均使用模拟后端，无外部模型服务或真实模型凭据。插件归档、已锁定 Core 镜像、`lbctl`、Docker 及 Compose v2 是 Job 输入/前提。此包装器使用已包含于 LangBot 依赖中的 PyYAML，验证 CLI 部署记录，并在安装中断后恢复所有权。

在具有 Docker 访问及检查选定容器进程权限的 Linux 主机运行。使用空闲专用 Docker 守护进程：当前 Box Runtime 启动清理可能移除另一个 Runtime 的沙箱。存在 Box 沙箱时 Job 拒绝启动。当前 `lbctl` 安装器还独立于其 HTTP 端口预留宿主机端口 5401 及 2280–2285。

在 `job.json` 中设置插件目录及 `lbctl` 可执行文件，然后运行：

```sh
uv run --no-sync python -m tools.runners.regression_job validate --profile tools/profiles/job.json
uv run --no-sync python -m tools.runners.regression_job run \
  --profile tools/profiles/job.json --output .qa/regression/job-001
```

`--duration`、`--rps` 及 `--workers` 覆盖每个负载阶段。每个输出目录必须为新目录。Job 清理策略是 `on-success`、`always` 或 `never`；管理整个部署，而套件清理管理复用部署时的 API 资源。`purge_data: false` 在移除容器后保留部署数据。失败 Job 默认保留环境；检查后使用：

```sh
uv run --no-sync python -m tools.runners.regression_job cleanup \
  --output .qa/regression/job-001
```

根 `summary.json` 为最终 Job 判定；`suite/` 含测量结果，`mock/requests.jsonl` 含后端记录，`services.log` 包含每个服务最多 10,000 行日志。生成凭据及部署输入保留在 `.private/`；分享结果文件，不分享该目录。Job 具有自己的 CLI locator/config，并在清理前记录部署身份。改变该身份使清理关闭式失败。清理使用已存 Job 状态，不要求原始配置档或插件输入文件。

Job 用 `mock-embedding` 替换真实嵌入模型。测量 LangBot/插件/Box/RAG 开销，而非真实模型推理成本或检索质量。在 Linux 运行 Job 管道检查：

```sh
uv run --no-sync python -m unittest discover -s tools/tests -p 'test_*.py' -v
```

## 本地插件生命周期

在可丢弃 Linux 栈上运行独立插件生命周期 Job：

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite plugin-lifecycle \
  --lbctl /path/to/lbctl --output .qa/plugin-lifecycle-001
```

其三条链安装无依赖的本地 Page 夹具，存储 Unicode 标记并配置它，再分别验证更新、重复安装与无效归档，或者初始化失败后显式重装已知良好包并再次更新。断言检查已完成任务状态、正在执行的版本、保留的配置及插件存储、唯一安装可见性。清理验证 API 移除及观察到的工作进程 PID 终止，包括其进程启动时间。600 秒预算为上限；有限用例结束后 Job 停止。

当前 HTTP 安装路径不承诺初始化失败后自动回滚。此 Job 验证显式恢复；独立的 `plugins.upgrade_recovery` 覆盖义务仍未宣称满足。失败代际必须不存在或拒绝 Page 调用。若 Core 自动恢复旧版本，则该版本必须通过完整配置、存储及 Page 判定。它使用现有运行器的栈准备及本地 HTTP 上传，仅安装内置夹具，不访问市场，默认不包含在 smoke 或 daily 中。用例、任务结果、工作进程身份及清理日志保存在 `gate/suite/` 下。

## 有限 Core 冒烟测试

使用 [`profiles/smoke.json`](../profiles/smoke.json) 在现有 Core 上进行有限功能检查。它通过 `lbctl` 准备 35 项资源，经 GeneralParsers 摄入 HTML 及纯文本夹具，然后执行 28 个用例/43 个请求。报告按阶段分组判定：

| 阶段 | 用例及独立检查 |
| --- | --- |
| 配置 | 身份及插件；供应商、模型、流水线及知识库回读；文档完成状态及工作区/知识库归属 |
| 入口 | 缺少或错误签名返回 HTTP 401 / code 40101，不创建群组 AgentRun；群聊验证有效签名 |
| 对话 | 普通及 Unicode 聊天；聊天、Box、RAG 群组均采用两个交错群、三轮及轮换成员；模型输入须保留此前用户/回复历史，无跨群历史 |
| 模型 | 慢 SSE 回复；HTTP 401、429、503 主模型失败后成功回退；记录的模型/状态/流式序列必须匹配 |
| 工具 | Docker 跨轮次写入/读取；一次模型响应含两次工具调用；预期退出码 7 并将分开的 stdout/stderr 返回模型 |
| 投递 | ASCII 及 Unicode 文件名/内容作为单个附件投递，字节精确 |
| 检索 | HTML 及文本解析/摄入、RAG 模型输入、两个具有不同哨兵及知识库归属的知识库检索、空知识库返回空列表 |

单独检查清理：删除日志记录的 API 资源并确认其 UUID 不在 CLI 列表回读中。证据写入 `cleanup-checks.json`；清理失败影响整体判定。

按上文使用内置场景及 `--record` 启动专用 `runners/mock_llm.py`。复制 smoke 配置档，配置 CLI 可执行文件/配置、服务 URL、插件归档、`vars.mock_records` 为模拟记录文件、`vars.core_db` 为目标 Core 的现有 SQLite `langbot.db`。套件必须读取这两个本地文件。保持夹具路径相对所复制配置档有效。此运行期间不要与其他流量共享模拟服务：回退检查比较各用例期间新增请求。

设置 `plugins: []` 复用已安装插件；LocalAgent、LangRAG 与 GeneralParsers 仍必须启用并初始化。嵌入端点必须提供已配置模型（默认 `all-MiniLM-L6-v2`）。生成是确定性模拟流量；Core、插件、Box、文档解析及检索正常执行。

```sh
uv run --no-sync python -m tools.runners.regression_suite validate --profile /path/to/smoke.json
uv run --no-sync python -m tools.runners.regression_suite run \
  --profile /path/to/smoke.json --output .qa/smoke-001
```

仅有正确回复不足以通过。每个流水线/群组请求必须匹配已认证工作区中的一个新 AgentRun，状态为 `completed`，且有持久化 `run.completed` 事件。账本以只读方式打开。该版本要求本地 SQLite 访问；仅远程 Core 及 PostgreSQL 账本不受支持。
观察超时不延长 Runner 截止时间，也不重试请求。未知结果使套件失败；该群后续轮次跳过，独立用例继续。预期工具退出码 7 仅在输出正确、智能体处理结果并正常完成时通过。

`summary.json` 包含整体及每阶段判定；退出码 0 表示全部检查及所需清理通过。`cases.json` 记录逐请求证据，`environment.json` 记录身份/能力/插件，`owned.json` 跟踪创建资源。成功运行删除这些 API 资源。失败默认保留；检查后使用：

```sh
uv run --no-sync python -m tools.runners.regression_suite cleanup \
  --profile /path/to/smoke.json --output .qa/smoke-001
```

Box 会话及 AgentRun 记录遵循复用服务的正常保留策略。smoke 拒绝负载覆盖标志。`stage` 标记用例；`fields` 按点分路径（包括数组索引）精确比较响应值，`forbid` 拒绝响应子字符串，`mock_requests` 检查实际模型/状态/流式序列。`box_exec` 默认退出码 0；错误处理用例可显式指定 `exit_code` 及 `stderr`。

使用全新部署时，在 `job.json` 选此套件；Job 提供 SQLite/记录路径并使用模拟嵌入。Smoke 跳过负载预热及计时阶段。上述专用 Docker 守护进程要求仍适用。

<a id="pr-smoke-gate"></a>

## PR 冒烟门槛

`Core Smoke` 在 GitHub 托管 Linux 运行器上并行运行回归工具测试及真实 Core 冒烟测试。冒烟从检出的候选版本启动 Core，使用仓库内 SDK、相同检出构建的插件、从所选 CLI ref（默认 `main`）构建的 `lbctl`、Docker Box 及模拟生成/嵌入。不需要模型凭据或访问开发者运行环境。
SDK CLI 将 LocalAgent、LangRAG 及 GeneralParsers 构建为 `.lbpkg` 归档。`plugins/manifest.json` 记录选择模式、插件版本、归档哈希及精确安装/就绪回读。构建日志同时保留。省略 `--plugins` 时仍可采用发布版本路径；参见[发布插件准备与重放](published-plugins.md)。

同一 Job 还在冒烟执行预算之外单独运行 `--required-suite shared_provider_concurrency`。八个对话各通过真实 Core、SDK Runtime、LocalAgent 及一个共享 LiteLLM 请求器完成两轮；仅远程生成使用回环模拟。契约检查重叠 token 计数、对话历史及持久化运行完成，拒绝 token 计数回退，并始终上传 JUnit 结果。

依赖安装、服务启动、沙箱镜像下载及插件安装属于准备。PR Job 使用 `--suite scenarios --scenario-groups
plugins`，包括 EssentialCommands 及 FAQManager，处于 300 秒执行防护下。其必需状态名仍为 `Core smoke (60s)`，以兼容分支规则。基础 `--suite smoke` 保留 60 秒预算，用于 28 用例/37 请求（每群两轮）、判定检查及 API 清理。缺失判定、失败检查或超时均使门槛失败。整个冷启动工作流包括独立并发契约，具有 15 分钟超时。

重现源码栈冒烟时，运行 [Core Smoke 工作流](../../.github/workflows/core-smoke.yml)中的命令。针对已准备现有栈单独运行门槛时使用：

```sh
uv run --no-sync python -m tools.runners.regression_gate \
  --profile /path/to/smoke.json --output .qa/gate-001
```

`gate.json` 记录预算、测量持续时间、判定及进程资源峰值。`resources.jsonl` 每秒采样已配置进程树（RSS、累计 CPU 时间、线程、文件描述符及 procfs 读取/写入计数），并记录 `system` 快照，含部署公开的 cgroup 内存/CPU 节流/IO 计数、宿主内存总计及 CPU/内存/IO PSI；套件产物含每用例耗时及业务证据。它们是诊断，不是经校准的性能回归阈值。Docker 沙箱资源采样仍在较长负载运行器中。
超时终止本地 Suite/CLI 进程组，不重试请求；复用的远程服务仍可能有进行中运行，因此清理前检查其保留的所有权日志。CI 随后拆除自身服务进程及所拥有沙箱。

工作流始终在 PR 上创建其两个检查，并取消被取代运行。
只改变栈永不读取的文件（`docs/`、`dev-docs/`、根 Markdown、`res/`、`desktop/`、`examples/`、大多数 `skills/`）的 PR 跳过 `Regression tools` 及 `Core runtime smoke`；`.github/actions/classify-test-changes/classify.py` 中的 `affects_smoke` 保存该列表。`Core smoke (60s)` 因此仅当两个 Job 均因该选择跳过时通过，其他跳过均失败。推送及手动运行永不跳过。
现有必需检查名称仍为 `Regression tools` 及 `Core smoke (60s)`。`Daily Endurance` 独立，不是合并要求。较长负载及浸泡测试使用现有 Suite 与 Job 入口，采用另行校准的延迟、吞吐及资源预算；一分钟冒烟不能替代它们。

本地 smoke、压力及浸泡测试使用的可选 JSON 可配置事务组合，参见[可配置 mixload](mixload.md)。它不改变下文描述的标准 Daily Job。

<a id="daily-user-journeys-and-real-clock-stability"></a>

## Daily 用户旅程与真实时钟稳定性

定时 Daily 与现有压力测试通道并行运行这些检查。不增加 PR 工作进程。手动完整 Daily 包含旅程及 Agent Team 作业。选择 `include_long_soak` 向手动完整运行添加单独 70 分钟浸泡测试。仅负载及仅 OpenSandbox 模式保持较窄范围。

| 证据 | 必须发生的行为 |
| --- | --- |
| [公开旅程](../../tests/daily/test_public_journeys.py) | Chromium 针对 Core 撤销两项集成中的一项。刷新活跃列表，通过 API 验证两项状态记录。复制具有非默认前缀的流水线，编辑副本、恢复它，并在整个过程中验证原件。比较私聊、共享群及每成员会话的同步与回调投递。将签名回调与接受的 ID 匹配，并验证两个机器人的公开历史。共享历史可用群组上下文，而监控保留各发言者。 |
| [PostgreSQL](../../.github/workflows/test-migrations.yml) | 针对 ORM 及已发布模式验证媒体写入、两种配置迁移及 URL 更新。持有真实行锁、中断刷新、验证旧 URL 可见，再重试。仅 SQLite 写入者测试仍在 SQLite 运行。 |
| [Valkey](../../tests/integration/vector/test_valkey_search.py) | 在可丢弃服务中使用 Search 模块验证向量、文本及混合查询、筛选、分页及删除。缺少客户端、模块或服务端使 JUnit 门槛失败。 |
| [外部 Runner](../../.github/workflows/external-runner-protocol.yml) | 对 Dify、Coze、n8n 比较私聊及共享群的新轮次与先前轮次，并验证每成员隔离。验证模拟供应商请求及最终接收者与内容。采集分支证据时跟踪 Core greenlet 切换。 |
| [Daily 旅程](../../.github/workflows/daily-journeys.yml) | 两个调度器作用于共享 SQLite 任务。将供应商收据与恢复、取消、确认丢失及安全重试匹配。验证重试边界、取消、暂停、耗尽尝试及经编辑目标。迁移含数据的修订 0066，检查首轮及范围状态。通过两个适配器和本地 Bot API 对端验证 Telegram。替换已安装 LangRAG 流水线中的文档，对照更新后回答及记录输入检查反向排序与格式错误重排器回退。 |
| 历史回归 | 定时运行中，[JUnit 检查](../../scripts/gates/check_regression_history.py)要求现有 Core、浏览器、Runner、LocalAgent 及外部协议作业中 16 份报告映射的用例。各用例必须出现一次并通过。此项检查执行。下文独立负向对照测量检测能力。 |
| [Agent Team](../../.github/workflows/daily-agent-team.yml) | 检查派发、重复投递、通知计数、任务/项目记忆与沙箱范围的全部四种组合、排队撤销及后续恢复。必需后端为 LongTermMemory。可选 PowerContext 验证需要自身服务。 |
| Artifact 生命周期 | 在 SQLite 及宿主夹具上加速过期，用 900 个真实秒数运行生命周期故障。要求所有故障场景、预期终结状态、原因及完成时间戳、稳定资源窗口，以及最终清理无保留内容。可选四小时加速作业保持独立。 |
| [真实时钟浸泡测试](../../.github/workflows/long-soak.yml) | 在 SQLite 与 Docker 上运行聊天、Box、检索及媒体 70 分钟。将耗时与请求持续时间比较，要求总体及各请求族达到分发下限。分别检查已接受请求、账本收尾、服务健康及资源漂移。仅配置为门槛时应用 P95 限制。使用直接手动工作流选择 PostgreSQL 或其他受支持时长。 |

在各自边界解读结果。拦截请求的浏览器测试证明 UI 行为。公开套件使用已构建资产、真实 HTTP 及打包 echo Runner。它检查轮次内收据身份，并通过历史发布及短静默窗口观察回调队列。窗口之外仍可能存在迟到重复。恢复测试使用模拟传输、两个调度器及 SQLite。
数据库断言与进程探针是独立证据。`tools/contracts` 下的注册表仅覆盖回归框架。不要将其通过检查数除以路由或产品功能数。

定时发送检查独立统计尝试与接受的投递。
连接拒绝、连接超时或显式服务不可用拒绝可在现有策略下重试。读取超时、连接重置、broken pipe 或不明确的服务端/网关响应必须让投递保持未知。适配器可提供更具体的 `ScheduleDeliveryError`。任何恢复循环均不得将不确定发送变为第二次自动投递。
接收器为测试替身。这不刻画适配器、代理或第三方消息服务内部的重试。

Telegram 对端及脚本化嵌入、重排及回答供应商检查集成路径。实时 IM 验收及真实模型质量要求独立证据。保持已有[公开评测](../evaluation/README.md)及可选 `tools.runners.regression_live` 模式与无需凭据的重放分开。

进行针对性的 Linux 运行时，采用链接工作流中的环境及依赖准备。Daily 目录排除在递归发现之外。从仓库根目录传入下方显式文件。

```sh
# Build web and install Chromium as in run-tests.yml before the public suite.
uv run --no-sync pytest --required-suite daily_public tests/daily/test_public_journeys.py
# Point TEST_POSTGRES_URL at a disposable PostgreSQL instance.
uv run --no-sync pytest --required-suite daily_postgres \
  tests/unit_tests/persistence/test_resource_urls.py \
  tests/unit_tests/persistence/test_bot_message_policy_migration.py \
  tests/unit_tests/persistence/test_remove_think_runner_only_migration.py \
  tests/integration/persistence/test_media_reference_postgres.py tests/daily/test_postgres_refresh.py
uv run --no-sync pytest --required-suite daily_journey \
  tests/daily/test_async_recovery.py tests/daily/test_upgrade_journey.py \
  tests/daily/test_platform_delivery.py tests/daily/test_rag_quality.py
uv run --no-sync pytest --required-suite historical_escapes tests/daily/test_historical_escapes.py
```

七个对照在私有源码副本中重现五个问题族（#3517、#3728、三个 Runner 上的 #2850、#2720 及 #2890）。同一用例须在变更前后通过，并在历史变更下因预期原因失败。过时源码锚点或收集错误使对照失败。仅在检查原始症状后更新锚点。每对照收据存于 Daily 旅程产物中的 `replay/`。

读取 `daily-verdict.json` 获取候选 SHA、UTC 完成时间、选定组及结果。检出失败可能不产生业务判定。`BASELINE_ONLY` 与 `INCOMPLETE` 不证明相对性能通过。使用每后端比较产物调查混合结果。

### 已安装浏览器验收

[Daily 浏览器作业](../../.github/workflows/daily-journeys.yml)仅构建一次 Web。每项功能获得全新 SQLite 工作区、Core 进程、已安装 SDK Runtime 及打包 QA Runner。Chromium 使用应用的 HTTP 及 WebSocket 接口。测试不拦截请求或替换 Core。大部分旅程从已认证夹具开始。登录及邀请用例验证账户表单本身。

| 功能 | 结果证明什么 |
| --- | --- |
| 工作区 | 已撤销邀请在干净重启后保持关闭。查看者通过第二个浏览器注册并登录。角色变化作用于编辑器，且所有者可看到获授权编辑。 |
| 聊天媒体 | 同名并发上传保留不同字节。删除附件持续不出现，编辑器打开时待处理图片经 Core 重启仍存续。对于文档及语音备注，将选定字节与已安装 Runner 计算的摘要比较，再验证浏览器刷新后的历史。 |
| 机器人 | 验证更改绑定并重启后的投递、阻止与解除阻止对话的效果、事件去重、管理员命令及并发聊天监控记录。 |
| 控制台 | 检查登录、独立副本、草稿隔离及离线或写入中断后的重试。两个打开的会话在 Core 重启后再次发送。 |
| 定时任务及工作流 | 验证暂停、编辑、恢复及手动触发。比较签名回环对端的接收者、文本及已接受回调数量。通过编辑器及第二个 HTTP 机器人检查已存图。 |
| 扩展 | 检查智能体调试及设置、技能元数据及持久化指令、真实本地 MCP 服务的工具发现及已选择插件授权。 |
| 知识 | 安装 LocalAgent 与 LangRAG。要求脚本化模型请求中有修订专属证据，验证恢复或删除文档后的检索，并对账不同标签页之间的竞争写入。 |

仅在带开发依赖、Chromium 及已构建 Web 应用的可丢弃 Linux 检出目录上运行。各次运行使用新输出目录。浏览器作业展示精确设置及日志检查。

```sh
out=$(mktemp -d)
export LANGBOT_BROWSER_RESULTS="$out/results"
export LANGBOT_LEGACY_PLUGIN_ROOT="$PWD/plugins"
uv run --no-sync pytest tests/daily/test_browser_journeys.py --required-suite daily_browser \
  --basetemp="$out/work" --junitxml="$out/journeys.xml" --tb=short -q
python tools/verify_junit.py "$out/journeys.xml"
python scripts/gates/check_browser_journeys.py "$out/results"
uv run --no-sync python -m tools.runners.log_scan \
  --input "$out/work/test_browser_*/core/*.log" "$out/work/test_browser_*/core/previous-*/*.log" \
  --allowlist tools/log_scan_allowlist.yaml --output "$out/log-scan"
```

重点诊断时直接选择功能，例如 `pytest 'tests/daily/test_browser_journeys.py::test_browser_roundtrip[bot]'`。保持[用例清单](../../tests/daily/browser_cases.json)与有意添加的测试一致。浏览器用例缺失、重复、跳过或失败使其组失败。仅有成功浏览器报告无法满足失败的接收器或模型断言。仅上传每功能 JSON 收据。保持原始浏览器报告、测试数据及账户状态私有。

重启替换 Core，保留其数据目录及独立 Runtime。每次替换必须产生新 PID 及新 Runner 回复。工作区用例要求正常退出。其他重启记录有界宽限期之后的任何强制终止。控制台还显式 kill Core，并保持停止直至保存失败。这些用例保持宿主及 Runtime 运行。不证明整机恢复、付费模型质量或真实消息平台兼容性。

<a id="daily-mixed-workload-contracts-and-faults"></a>

## Daily 混合负载、契约与故障

`Daily Endurance` 工作流在 UTC 19:23（Asia/Shanghai 03:23）运行。混合、契约及故障通道各自启动独立 Core/Runtime/Box 部署。手动派发可选择单个通道或全部三个。
[Daily Endurance 工作流](../../.github/workflows/daily-endurance.yml)

混合模式使用现有 `endurance` 配置档及测试框架：

- 三个签名 HTTP 机器人将聊天、Box 工具及 RAG 流量路由至独立流水线。LocalAgent、LangRAG 与 GeneralParsers 从当前检出构建并安装一次。三个独立回环生成服务器支撑不同供应商；嵌入使用自身供应商及主模拟端点，不作为额外生成后端计数。
- 首阶段运行 8 群、每群 3 位轮换成员、2 目标 RPS 及 8 个工作线程，持续 180 秒，随后冷却 30 秒。第二阶段保留这些对话并扩展到 16 群、4 目标 RPS 及 12 个工作线程，持续 300 秒，随后冷却 60 秒。聊天/Box/RAG `2/1/1` 组合在每阶段创建至少两个 Box 群组。群内串行、跨群并发；工作线程限制进行中请求，而不是产生无界客户端积压。
- Box 复用仍限定为每群组，而非整条流水线。每次 exec 报告真实 hostname。验收检查观察到的供应商请求 token、群组历史、来源机器人、不同且复用的 Box 身份、重叠的持久化 Box 工具事件时间窗。仅配置群组或工作线程数量不能证明并发执行。事件窗包含传输及调度，而非 CPU 计时。

手动派发默认保留上述两阶段（570 秒，执行防护为 900 秒）。定时运行及手动 `extended_load=true` 在两种数据库均使用 [nightly-pressure.json](../profiles/nightly-pressure.json)。初始阶段与之前运行保持可比。每个数据库通道中的四个阶段共享同一部署及对话状态。

| 阶段 | 持续时间 | 目标 RPS | 工作线程 | 群组 | 冷却 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mixed-normal | 180 s | 2 | 8 | 8 | 30 s |
| mixed-expanded | 300 s | 4 | 12 | 16 | 60 s |
| mixed-pressure | 900 s | 6 | 20 | 24 | 90 s |
| mixed-recovery | 180 s | 2 | 8 | 8 | 120 s |

四阶段在含冷却的 31 分钟内每数据库计划 7,320 个请求。每个混合套件在准备后具有 2,400 秒防护。SQLite 及 PostgreSQL Job 并行运行，各自独立 60 分钟限制。
压力阶段后额外 Box 群组停止接收流量。其 300 秒空闲超时可在恢复期间过期。120 秒最终冷却为 30 秒回收器周期及清理留出时间，再进行最终 30 秒零队列检查。原始八群继续接收恢复轮次。
验证器检查每次扩展及收缩的群组集合，并要求原始群组在压力后保持连续轮次号。对账各阶段实际与请求负载设置、耗时及收据计数。缺少阶段证据使验收失败。比较正常及恢复吞吐、峰值 HTTP 并发、调度滞后、每用例 P95 及每成功请求 CPU。始终将实际分发占计划请求比例与成功 RPS 一并报告。

编辑现有 `groups.json`/`endurance.json` 配置档以设置已准备栈的负载。通用 Suite 也接受 `--groups`、`--members-per-group`、`--rps`、`--workers` 及 `--duration` 覆盖。

`gate/mixed.json` 记录独立混合负载判定及观察计数。每阶段保留请求、群组成员、HTTP 重叠、AgentRun 对账、活跃容器/会话数量及采样队列负载/冷却观察。缺失指标保持 `unknown`，使混合验收不完整。每阶段必须观察全部四项队列指标及其最终冷却窗口全程零队列。每个生成供应商必须在记录的服务时间与另一个供应商重叠；不要求三方交集。采样到活跃 Box 会话或容器本身不能证明忙碌执行。业务、健康、资源及混合证据失败仍使 Job 失败。吞吐/P95 在托管运行器上保持观察项；未校准或变更性能阈值。

Daily 混合表并排比较阶段。未发送请求从未到达服务端。成功 RPS 含排空时间，各用例 P95 覆盖成功请求。
平均 Core CPU 使用首尾负载样本的进程树 CPU 秒数变化除以其经过时间。估算每成功请求 CPU 将相同变化除以阶段全部成功次数，包含失败请求及后台工作的 CPU 花费。缺失样本、计数回退或 Core PID/启动时间变化给出 `n/a`。旧版样本不能排除计数更高的重启。只比较相当运行器上的相似负载。

契约与故障通道各在 300 秒执行防护下运行一次 `--suite scenarios`。各自运行基础用例及其通道分组：

| 分组 | 有限契约检查保留的行为 |
|---|---|
| `faults` | 取消/超时清理、模型重试副作用、部分流失败、耗尽回退、Box 路径拒绝 |
| `resources` | API key 撤销、直接智能体执行、删除文档并保留检索对照 |
| `plugins` | EssentialCommands 不执行模型/AgentRun；FAQManager Page API CRUD 及搜索新鲜度 |
| `lifecycle` | 签名 HTTP 回调 5xx 重试身份及后续投递 |

契约通道默认 `resources lifecycle plugins` 并安装 EssentialCommands 与 FAQManager。手动派发可通过 `scenario_groups` 及 `extra_plugins` 覆盖选择。故障通道选择 `faults`，默认通过 `restart_services` 检查所属 Core 与 Runtime 重启。契约通道采集源码覆盖率。各通道使用一个工作区。API 契约、真实 Dify/n8n、技能持久化及升级与迁移检查有各自工作流输入及证据。

在带空闲 Docker 守护进程的可丢弃 Linux 主机运行三个通道。较短手动混合运行省略负载配置档及预算标志。

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite endurance \
  --load-profile tools/profiles/nightly-pressure.json --budget-seconds 2400 \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/mixed-001

uv run --no-sync python -m tools.runners.regression_ci --suite scenarios \
  --scenario-groups resources lifecycle plugins --collect-coverage \
  --lbctl /path/to/lbctl --plugins plugins \
  --extra-plugins misc/EssentialCommands misc/FAQManager --output .qa/contracts-001

uv run --no-sync python -m tools.runners.regression_ci --suite scenarios \
  --scenario-groups faults --restart-services \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/faults-001
```

旧 `--suite daily` 重复场景入口仍可用于显式复现，但定时任务不再选择它。`smoke` 及 `scenarios` 保留 60 秒及 300 秒防护。源码模式安装选定检出版本的插件；省略 `--plugins` 保留发布包路径。缺失或不兼容包使准备失败。全部运行保留所有权范围清理，仅停止属于该运行的进程及沙箱。GitHub 将模式、判定、阶段记录、模拟请求及服务日志保留 30 天（含失败）；不上传 `.private/` 凭据。

## 持久状态生命周期 Job

在相同可丢弃 Linux 栈运行有限状态 Job：

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite state \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/state-001
```

依赖链创建流水线、模型绑定、HTTP 机器人及隔离知识库。通过 Runtime 与 Core 重启验证对话历史及精确文档内容，改变流水线模型并替换一个文档，同时保留对照文档，然后在 Core 再次重启后重复回读。删除全部文档须使文件列表及检索均为空；普通 Suite 清理检查所属配置资源。

业务链具有 270 秒预算及 30 秒清理预留；插件安装与初始服务启动在预算之外。`gate/suite/cases.json` 保留断言、进程替换收据、精确 HTTP 状态及检索内容。已认证监控请求回读每个精确完成运行及其对话 ID，并在后续进程替换后验证选定历史运行。缺失阶段或断言失败使 Job 失败。该 Job 为可选启用，不改变 Smoke 或 Daily 调度。它检查正常进程重启持久性，而非突然断电或迁移。

## 共享 PR 与 Daily API 契约作业

PR API Job 在相关 Core 变更上按固定顺序运行全部七条链一次。Daily 按固定顺序运行相同链，再以 GitHub run ID 作为洗牌种子随机排序运行（14 条用例记录）。各链内部请求保持创建/读取/更新/删除顺序。种子重放链的排序；资源名称与凭据在每次运行中唯一。

在可丢弃 Linux/Docker 主机运行 PR 配置档或重放 Daily：

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite api --api-fixed-only \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/api-pr-001
uv run --no-sync python -m tools.runners.regression_ci --suite api --api-seed 20261028 \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/api-daily-001
```

两者准备之后均具有 600 秒执行防护，以及包含准备的 15 分钟 CI 作业超时。GitHub Actions 将各自独立的 `pr-api-<run_id>-<attempt>` 与 `daily-api-<run_id>-<attempt>` 产物保留 30 天。

这些链覆盖供应商与 LLM/嵌入/重排模型 CRUD、流水线扩展验证、API key 权限/撤销、技能文件及修订版本冲突，以及禁用的 MCP 配置。检查要求 HTTP/业务状态匹配、回读已存状态，并拒绝无效请求后意外变更。资源携带唯一所有权标记，在 `finally` 中删除；API key 被撤销。清理错误仍算失败。MCP 夹具保持禁用并使用回环地址。该 Job 不验证外部 MCP 服务、真实模型推理、并发 API 变更或跨工作区隔离。

检查 `gate/gate.json` 获取判定、种子及精确用例顺序；`gate/suite/cases.json` 获取契约 ID、轮次、HTTP 步骤、具名断言及清理；`gate/suite/coverage.json` 获取观察到的路由模板及行为契约。HTTP 路由命中包括被拒绝请求，不证明该路由背后全部行为。无效 MCP 模式必须返回 HTTP 400 并保留原配置不变。任一契约或清理失败使 Job 失败。

## 读取已保存回归报告

传入包含 `gate/` 的目录。命令读取现有证据并将 Markdown 写到 stdout。运行失败或不完整以状态 1 退出。

```sh
python -m tools.runners.regression_report api-fixed .qa/api
python -m tools.runners.regression_report api-daily /path/to/unpacked-daily-api-artifact
python -m tools.runners.regression_report daily /path/to/unpacked-daily-artifact/daily
python -m tools.runners.regression_report core-smoke .qa/core-smoke
```

对于 Daily，解包产物时将 `daily-workload.txt` 保留在运行目录旁边。
CI 还提供被测 SHA 及运行器步骤结果。可通过 `--help` 查看这些可选输入。

## 并发隔离 Job

在可丢弃 Linux/Docker 主机运行这个有限 Job：

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite isolation \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/isolation-001
```

它在一个工作区使用两个并发请求。三个场景覆盖同一流水线上的两个会话、不同流水线/模型上的两个会话，以及在相邻对话完成时取消活跃 Box 工具。前两个场景各在每会话进行两轮，检查请求 token、上轮历史、机器人身份、模型路由及精确终结结果。取消场景复用延迟副作用检查，并要求 Box 进入空闲。只读账本区间必须重叠；串行执行不能作为并发测试通过。每个接受请求须精确匹配一个终结运行，模拟记录须恰好包含所属模型调用。

HTTP 机器人 `/sync` 收集累积流快照，因此每个文本组件必须为该请求预期回复的单调前缀，最后一项必须完整。Job 无法在这个有损端点统计最终投递帧。300 秒防护限制准备后执行；没有吞吐或延迟阈值。`gate/suite/cases.json` 保留逐请求证据，`gate/gate.json` 保留总体判定。该 Job 显式运行，不改变默认 Daily 或 PR 冒烟用例。不测试跨工作区隔离或高并发。

## CLI 兼容性检查

在相同可丢弃 Linux 主机运行：

```sh
uv run --no-sync python -m tools.runners.regression_ci --suite cli \
  --lbctl /path/to/lbctl --plugins plugins --output .qa/cli-001
```

该有限 Job 检查工作区身份、能力发现、流水线创建/读取/更新/删除及无效凭据。它使用提供的 CLI 二进制并记录版本；验证持续演进的 CLI 时选择最新稳定发布版本。

断言允许额外输出字段及人可读措辞变化。工作区身份、已创建资源身份、实际后端状态、清理及认证失败时非零退出仍为必需。HTTP 回读提供独立判定，因此仅有零退出码不能证明变更通过。该套件可选启用，不新增 Daily 调度或 PR 门槛。

## 持续回归及基线比较

[`profiles/endurance.json`](../profiles/endurance.json)运行前述两阶段 8 群至 16 群的聊天/Box/RAG 阶梯负载，各阶段后冷却。按 smoke 方式配置其 CLI 上下文、插件输入、模型端点、Core SQLite 路径及 Core/Runtime/Box PID 文件。设置 `plugins: []` 复用已初始化插件。将 `observe.box_data_root` 配置为目标部署的 Box 挂载根；调用者须具有 Docker 检查访问权。不要在共享守护进程启动另一个 Box Runtime。通用 Suite 及发布 Job 运行该配置档的业务及资源检查。独立线协议/供应商/Box 并发及冷却判定由 `regression_ci --suite endurance` 提供。

```sh
uv run --no-sync python -m tools.runners.regression_suite validate \
  --profile /path/to/endurance.json
uv run --no-sync python -m tools.runners.regression_suite run \
  --profile /path/to/endurance.json --output .qa/endurance-baseline
# --duration overrides each phase; edit phase durations separately to preserve the ramp.
```

该配置档不只检查回复文本：

- 每项 Runner 请求对账到一个具有已持久化完成事件的已完成 AgentRun；Box 额外验证两个真实 Docker exec 结果。排空及冷却之后，该阶段对话的完整运行集合必须与已验证集合匹配。延迟出现的额外运行、缺失运行及非终结运行均失败。
- 必须投递至少 90% 目标成功吞吐，并满足每用例 P95 限制。报告保留计划/实际数量、调度延迟及请求排空时间。负载由工作线程数量及串行群组会话限定；它不是开放到达速率容量基准。
- 比较冷却最后 30 秒的进程 RSS、FD、线程及进程数量中位数与首分钟之后的稳定窗口。单独检查 Docker 内存、PID 及容器数量，因为沙箱进程不是 Box 服务的子进程。如果发现的容器在采集 stats 前消失，采样器刷新集合并重试一次，保留首次错误及成员变化。多个流一同结束时，每行错误必须为 EOF，stdout 必须为空，且消失的容器数至少相同。重试失败、缺少样本及预算超出仍使运行失败。Docker CI 发现挂载于 Box 数据目录 `workspaces/` 子树下的容器。已验证 Box 命令的阶段必须观察到正在运行的容器。

提供的限制是初始 QA 预算，不是产品 SLO 或泄漏证明。固定群组避免有意会话增长被误判为泄漏；Core 及插件缓存仍可合法保留内存。更改预算前检查失败。进程树 CPU 保持原始诊断：子进程退出可能降低累计总和，因此不作为 CPU 回归判定。

`requests.jsonl` 将分发/响应延迟与账本设置及结果验证分开。资源样本写入 `resources.jsonl`；`summary.json` 包含吞吐、延迟、恢复及账本收尾结果。失败运行保留资源及证据。检查后，普通 Suite 清理命令仅移除所属 API 资源。

比较同一专用测试主机的两个成功运行：

```sh
uv run --no-sync python -m tools.runners.regression_analysis \
  --baseline .qa/endurance-baseline --candidate .qa/endurance-candidate \
  --output .qa/comparison.json
```

比较拒绝失败运行、缺少依赖证据、不同的启用插件版本、夹具、展开用例/资源输入、阶段结构、预算或观察主机身份。两次运行必须使用完全相同的负载/分析/冒烟判定文件及模拟场景；其哈希记录在契约中。目标 URL 主机、端口及凭据可以不同；URL scheme 与路径、模型名称及实际刺激变量仍属于契约。两次运行必须使用相同硬件分配、模型后端及后台负载；契约不自动证明这些外部条件。
默认比较最多允许 20% P95 增长及 10% 成功吞吐下降，要求两次运行各用例至少 30 次请求，并拒绝无效指标或不完整账本收尾。根据主机上的重复对照设置容差。

对于未锁定的定时 Daily 运行，仅限相同插件版本或相同判定文件 SHA-256 摘要的变更，在两次运行均通过每阶段证据检查后开启新序列，包括持续负载后半程正分发吞吐。报告记录 `BASELINE_ONLY`，带 `passed: false` 且无相对指标。Job 可完成并作为下一次定时参考。手动比较、已锁定基线、其他负载字段变化及证据缺失保持严格。可比较对仍执行回归阈值。
参考早于 OpenSandbox 时，当前 OpenSandbox Job 仍需通过，此 Daily 才能成为参考。

在评估预算及可重复性期间，将较长测试保留在一分钟合并门槛之外。发布部署 Job 可选择相同配置档，并提供账本路径及进程 ID；该全新部署路径仍需独立端到端验证。

## 业务行为覆盖率

`contracts/regression_contracts.json` 独立于负载重复请求次数声明行为义务。它包含明确未实现的风险（取消、重启恢复、凭据撤销、工作区隔离、PostgreSQL 对等、真实适配器及嵌入）。这是已注册范围的覆盖率，而非所有产品行为或 API 端点的百分比。

运行器在执行时记录具名断言。缺少断言证据的绿色旧版请求是**不完整**的。已评估失败断言计为已覆盖且失败；断言前超时不计覆盖。具有多个必需断言的契约仅在全部均被观察到时通过。重复观察不能掩盖不完整或失败轮次。历史契约要求后续轮次，而非仅初始回复。数据库/Box 事件检查作为灰盒证据单独报告。

报告区分 `passed`、`failed`、`incomplete`、`skipped`、`not_run`（存在测试但未执行）及 `missing_test`。覆盖率及通过率具有不同分母。目录指纹标识已注册分母。无契约的新用例名称显示为未分类；格式错误证据报告为错误，而非静默接受。

源码路由清单发现当前静态 RouterGroup HTTP 声明，并标识未链接行为契约的路由。链接描述测试意图；不是已观察的 HTTP 命中，也不证明每种方法行为均被测试。动态路由、WebSocket 及平台分发路由在此静态清单之外。完整源码位置及任何未解析声明保留在 `coverage.json`；新增声明无需编辑用例列表即可出现。

```sh
python -m tools.runners.regression_coverage --run .qa/smoke/suite \
  --run .qa/endurance/suite --output .qa/behavior-coverage
```

`coverage.json` 及 `coverage.md` 由 Suite 写入。CI 消费者可以将这些文件发布为产物。未覆盖契约不添加合并门槛。证据文件缺失或损坏是报告失败；报告仍可检查。

传入 `--http-log /path/to/core.log` 以纳入来自 Hypercorn 访问记录的观察到的方法、声明的路由模板及状态数量。该报告不保留查询字符串及资源标识符。未匹配请求按方法/状态计数；webhook 子路径不是独立声明路由。
缺少日志或日志中无可识别访问记录属于证据错误。HTTP 命中与断言覆盖保持分离。

`scenarios.expanded_profile()` 从冒烟夹具构建 46 个有限用例（两个群及三轮时 86 个请求）。新增签名入口拒绝、API 认证、群组重置/历史隔离、工具恢复及空检索用例。将其返回配置档与现有夹具路径一起保存，将 `cli.config` 绑定到目标工作区，并通过 `runners/regression_suite.py` 运行。其三个 `mock-daily-*` 模型需要匹配的扩展模拟场景夹具。该配置档验证一个已认证工作区；OSS 不支持创建第二个工作区。多个资源或群组 ID 不能证明跨工作区隔离。

## 在共享预算内重复有限场景

将以下添加到有限 smoke/scenario 配置档中，以重复运行其有序用例：

```json
"execution": {
  "total_seconds": 1800,
  "drain_seconds": 120,
  "cooldown_seconds": 60
}
```

使用 `python -m tools.runners.regression_suite run --profile ... --output ...` 入口运行。安装及插件就绪先于共享时钟；时钟在创建场景资源前立即启动。覆盖准备、用例执行、所属资源清理及最终静默采样。现有清理策略仍适用；失败运行后必须清理的可丢弃部署使用 `cleanup: "always"`。保留外层进程/环境监督器作为硬墙钟时间兜底：socket 超时限制单次 I/O 等待，本地进程终止无法取消服务端已接受工作。

首轮要求每个已配置用例及群组轮次。缺少项为 `INCOMPLETE`，返回非零。后续循环可选：在排空/清理预留前停止准入，包括用例及轮次之间。未完成的可选循环并不单独使运行失败。每个已尝试失败/未知结果均保留记录；未知结果在当前循环独立用例完成后停止后续循环。产生副作用的请求永不重试。已知对话 AgentRun 在收尾时再次对账，检查意外/未完成运行。缺少会话身份的结果仍为未知。

`cases.json` 保留每条已尝试记录及其循环编号；`cycles.json` 记录各循环完成情况及状态。`execution.json` 记录阶段耗时。`resources.jsonl` 使用现有负载/冷却格式加具体阶段；现有 `resource_limits` 适用，包括缺少恢复证据导致失败。最终摘要区分 `FAIL` 与 `INCOMPLETE`；两者都返回非零。
CLI 与部署 Job 共享同一资源清理、静默采样、最终账本对账、覆盖率报告及判定。Job 在部分资源准备后保留该序列；其环境拆除遵循套件结果及自身清理策略。
采样在场景资源创建前开始，因此选择现有预热窗口来覆盖测量的准备及初始用例预热。

重复用例创建新群组/对话身份。摘要记录观察到的会话/运行计数及所属 API 资源数。历史、Box 复用键及空闲过期保留其产品语义，因此重复会话可能有意增加已存测试数据及活跃沙箱。资源预算失败仍为失败；测量稳定复用时使用显式有界配置档。
清理仅使用 `owned.json`，并检查已认证工作区。不删除任意历史、文件或容器；部署所有者处理其外层拆除。最终静默期持续已配置冷却时间，受剩余总预算限制。提前中止不等待用尽未使用执行预算。清理或排空超出预留终点为失败。

有限场景将成功请求速率及完整步骤 P95 记录为观察值（步骤包含验证）。负载配置档可设置 `performance_mode: "observe"`，记录吞吐及延迟，同时仅禁用已配置 RPS/P95 阈值。业务断言、未解析结果、健康失败及进程/容器资源限制仍决定是否成功。对于现有基准用户，默认负载模式仍为 `gate`。
