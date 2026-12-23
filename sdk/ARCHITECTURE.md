# 架构

本文说明 LangBot 单体仓库 `sdk/` 中插件 SDK（原 `langbot-plugin-sdk` 仓库）的架构，解释持久结构及跨进程契约。工作规则、命令及常见陷阱见 `AGENTS.md`。

## 本包是什么

插件 SDK 是 LangBot 插件与沙箱系统背后的基础设施包。它以 `langbot-plugin` 发布到 PyPI（标签 `sdk/vX.Y.Z`）。Core 源码安装将精确包依赖解析为当前检出的可编辑 `sdk/`；独立 Core PyPI 包保留已发布依赖。

该包有四个角色：

- **插件 SDK**：插件作者导入的公开 API 与实体。
- **CLI**：`lbp`，用于生成脚手架、运行、调试、构建、发布及启动运行时。
- **Plugin Runtime**：`lbp rt`，管理插件包及插件进程的宿主进程。
- **Box Runtime**：`lbp box`，LangBot Box 子系统所用的沙箱运行时。

`src/langbot_plugin/runtime/` 下的运行时代码采用 AGPL；包的其他部分采用 Apache 2.0。

## 仓库边界

SDK 与 LangBot 共用仓库，但独立进行版本管理和发布。

- LangBot Core（`../src/langbot/`）负责产品行为、HTTP API、Web UI、平台适配器、流水线执行、模型/工具编排、持久化、技能集成及 LangBot 侧运行时连接器。
- SDK（`sdk/`）负责插件作者 API、共享消息/事件/上下文实体、action RPC 协议、执行无关的文件系统技能存储、`lbp`、Plugin Runtime 实现及 Box Runtime 实现。
- 插件直接导入该包；LangBot 也导入它以使用共享实体及运行时协议。

若变更影响共享实体、组件契约、action 名称/载荷、运行时行为或 Box 模型，在同一 PR 中修改并测试 SDK 与 Core。基于源码的 Core 部署直接使用该检出目录；发布独立 Core PyPI 包要求先发布匹配 SDK。

## 顶层布局

```text
sdk/
├── src/langbot_plugin/
│   ├── api/                  # Public plugin-author SDK
│   │   ├── definition/       # BasePlugin, components, manifests
│   │   ├── entities/         # Contexts, events, builtin platform/provider models
│   │   └── proxies/          # APIs exposed to plugin code
│   ├── cli/                  # `lbp` entrypoint and subcommands
│   ├── runtime/              # Plugin Runtime (`lbp rt`)
│   ├── box/                  # Box Runtime (`lbp box`)
│   ├── skill_store.py        # Execution-independent Skill package storage
│   ├── workspace.py          # Neutral Workspace namespace identity
│   ├── entities/io/          # Action RPC request/response/error/action models
│   ├── assets/               # Scaffolding templates and page SDK asset
│   └── utils/
├── docs/                     # Supplemental protocol/component docs
├── tests/                    # Unit and black-box tests
├── pyproject.toml
└── README.md
```

## 公开插件 SDK

面向插件的 API 位于 `src/langbot_plugin/api/` 下。

- `definition/plugin.py` 定义 `BasePlugin`。
- `definition/components/` 定义组件基类。
- `definition/components/manifest.py` 定义组件 manifest 模型。插件 manifest 可同时设置 `execution.sharedRuntime: shared-runtime-v1` 与 `execution.componentModel: stateless-v1`；省略时保留旧版专用对象模型。
- `certification.py` 定义可选 ZIP 注释认证封装。它规范化封装 JSON，通过移除注释规范化 ZIP 摘要，并验证签名 manifest 身份及运行时配置档，不改变未签名归档输出。新证书仅用于 Cloud 跨租户共享一个工作进程及一个插件/组件单例，而非专用模式；缺少已签名无状态组件模型的旧 v1 声明无法授权共享。
- `entities/` 定义 LangBot、运行时及插件代码之间传递的事件/上下文/消息/供应商数据模型。
- `proxies/` 定义插件可回调 LangBot 的方法，例如消息、存储、模型调用、工具、RAG、解析器及限定查询范围的 API。

插件通过八种组件类型扩展 LangBot：

- `Command`
- `Tool`
- `EventListener`
- `KnowledgeEngine`
- `Parser`
- `Page`
- `Webhook`（公开 HTTP 入口；调用方由插件验证）
- `Runner`（智能体执行及事件处理）

CLI 通过 `lbp comp <Type>` 生成组件脚手架。组件模板位于 `src/langbot_plugin/assets/templates/` 下；生成逻辑位于 `src/langbot_plugin/cli/gen/` 下。

## CLI 架构

`lbp` 在 `pyproject.toml` 中声明，入口为 `src/langbot_plugin/cli:main`，由 `src/langbot_plugin/cli/__init__.py` 实现。

子命令：

- `init`：生成插件项目脚手架。
- `comp`：生成插件组件。
- `run`：针对 Runtime 调试服务器运行/远程调试插件。
- `build`：打包插件 ZIP。
- `publish`：将插件发布到市场。
- `login` / `logout`：市场认证。
- `rt`：启动 Plugin Runtime。
- `box`：启动 Box Runtime。
- `ver`：输出包版本。

子命令实现位于 `cli/commands/`、`cli/run/` 及 `cli/gen/` 中。CLI i18n 位于 `cli/locales/` 中。

## Action RPC 协议

流式调用方可在请求封装中发送 `stream_flow_control: 1`。支持的发送方使用从 1 开始的 `stream_index` 为数据响应编号，允许每个流有八个未确认帧。处理四帧之后，调用方发送 `__stream_ack`，携带原始 `seq_id` 及累计 `index`，使用原始不可变安装上下文。发送方验证上下文及索引，再返还额度。ACK 准入有独立的有界容量，与业务 action 及取消/心跳容量分离。
只有该流的生产者等待额度；连接路由器永不等待消费者队列。各转发跳独立协商。

每个流式帧限制为序列化 UTF-8 1 MiB，每个接收缓冲区限制为 128 帧/8 MiB。超大帧或旧版溢出属于终止错误，绝不静默丢弃增量。旧发送方忽略可选请求字段；无 `stream_index` 时调用方不发送 ACK，保留有界旧版路由。旧调用方省略此字段，所以新发送方保留旧版推送行为。
此兼容性不在旧版转发跳上提供背压；所有跳都必须升级才能端到端流控。未完成/失败/关闭的消费者尽力发送范围限定的取消，生产者显式关闭迭代器。线协议超时限制空闲读取及 ACK 等待时间，不限制应用代码处理产出值的任意耗时。

运行时协议是通过 stdio 或 WebSocket 的双向 action RPC 协议。由 `runtime/io/handler.py` 及 `entities/io/` 下的数据模型实现。

Core 在其 Runtime 控制 WebSocket 上针对不超过 4 KiB 的 ASCII 文本消息选择启用内联 JSON 解码及封装验证。读取器在每条此类消息之后让出执行，包括格式错误输入。更大或非 ASCII 消息保留有界执行器路径。其他连接保留现有编解码策略。不会改变线协议格式，也不改变准入、安装绑定、流额度及取消检查。

在同一连接中，有界遍历符合 4 KiB 预算时，Core 可内联编码普通 `ActionResponse`，预算包括 JSON 转义、字段名及每节点工作。该路径复用标准序列化器，在发送前让出执行。请求、自定义模型、深层或超大值及保留的传输控制工作保留原有执行器路径。

可选本地诊断还可独立于请求采样记录进程时间区间。`utils.perf.record_process` 接收墙钟开始时间及纳秒持续时间，永不继承 Run、trace 或父 span。Core 用其记录完整 GC 暂停及观察窗口。旧 SDK 仍支持无这些进程区间的请求追踪。

请求结构：

```json
{ "seq_id": 1, "action": "action_name", "data": {} }
```

租户范围的控制 action 必须携带完整、可信安装绑定，不在 action 载荷中放置权限：

```json
{
  "seq_id": 1,
  "action": "action_name",
  "data": {},
  "context": {
    "instance_uuid": "instance-id",
    "workspace_uuid": "workspace-id",
    "placement_generation": 1,
    "installation_uuid": "installation-id",
    "runtime_revision": 1,
    "artifact_digest": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  }
}
```

`SET_RUNTIME_CONFIG` 是实例范围握手。它不携带工作区上下文，接受此冻结载荷：

```json
{
  "runtime_identity": {
    "instance_uuid": "instance-id",
    "runtime_id": "short-lived-runtime-id"
  },
  "worker_policy": {
    "max_cpus": 1.0,
    "max_memory_mb": 512,
    "max_pids": 128,
    "max_open_files": 256,
    "max_file_size_mb": 512,
    "max_concurrent_restarts": 1,
    "restart_failure_threshold": 8,
    "restart_failure_window_seconds": 30.0,
    "restart_circuit_open_seconds": 60.0,
    "require_hard_limits": true
  },
  "runtime_profile": "shared",
  "cloud_service_url": "https://space.langbot.app"
}
```

Runtime 身份及工作进程策略在控制重连后可以精确重复，但在 Runtime 进程生命周期内不可更改。新的已认证控制 handler 以原子方式取代旧 handler；即使旧传输尚未关闭，旧请求也失败。

握手后，每个租户范围的 LangBot 到 Runtime action（包括文件分块）都要求完整不可变元组 `(instance_uuid, workspace_uuid, placement_generation, installation_uuid,
runtime_revision, artifact_digest)`。上下文缺失、不同实例或尝试重新绑定代际/修订/资产均关闭式失败。实例范围 action 拒绝租户上下文。插件载荷字段永远不对这些绑定具有权威性。

在 `shared` 配置档中，`PluginManager` 按完整安装绑定索引期望状态。每个期望状态条目有增量字段 `execution_mode`：省略或 `dedicated` 保留历史每安装单进程行为，而 `shared-runtime-v1` 使已认证 `shared-runtime-v1` 安装加入摘要范围的工作进程池。Core 负责仅在认证成功后选择 `shared-runtime-v1`；Runtime 永不从租户控制的 manifest 数据推断共享权限。实例范围 `RECONCILE_PLUGIN_INSTALLATIONS` action 重放权威集合，而租户范围 `APPLY_PLUGIN_INSTALLATION` 及 `REMOVE_PLUGIN_INSTALLATION` action 更改一个安装。更新的放置代际或 Runtime 修订立即隔离旧工作进程；陈旧或跨工作区转换关闭式失败。

专用已启用安装仍由安装范围 Supervisor 拥有。已认证共享工作进程以原始资产摘要作为键，目前池大小为一：首个 slot 附加时启动，最后一个 slot 分离时停止。共享该进程的安装使用一个 `BasePlugin` 及每种组件的一个实例。轻量 slot 保留不可变配置快照、Host 权限、修订版本及任务所有权。调用本地上下文选择 slot；配置更新替换该快照而不重建组件。修订与代际隔离移除精确陈旧 slot，取消其进行中 action，防止分离后的后台调用。

意外工作进程退出通过有界指数退避恢复。禁用、移除、放置代际变化、Runtime 修订变化及关闭在旧 Supervisor 能重新启动之前对其隔离，而对账与控制重连恢复权威期望集合。

重启尝试也经过一个 Runtime 级协调器。启动在工作进程完成初始化前受到全局限制；配置的时间窗口内反复意外退出会打开熔断器。冷却后恰好允许一个半开探针启动，且须保持稳定才关闭熔断器。30 秒内未就绪的子进程取消并回收。协调器汇总计数通过 Runtime 健康状态公开，不含安装或工作区身份。初始启动共用准入门槛，但仅 Supervisor 发起的重试计入 `restart_attempts_total`。
每种工作进程模式的 `restart_backoff` 报告最近仍活跃等待的计划延迟（无活跃等待时为零）以及所有等待累计的计划秒数，包括后来取消的等待。

插件包对照 `artifact_digest` 验证，并一次解压到只读 `artifacts/sha256/<digest>/code` 目录树。安装可共享该代码树。专用模式为每项安装分配独立进程及私有 `home`、`tmp`、`data` 目录。已认证共享工作进程不挂载安装或租户可写目录；其可写暂存区属于摘要进程，租户状态必须通过 Host action。专用工作进程能力绑定一个完整安装元组；调用范围读取插件自身配置（由 `INITIALIZE_PLUGIN` 写入，因此在 `initialize()` 中可见），不会在 action 返回时撤销，因此由 `initialize()` 或 handler 启动的后台任务保留该安装的 Host 权限。嵌套其中的 Runner 调用仍在运行结束时撤销。共享工作进程能力额外绑定其摘要；注册后，每个 slot RPC 携带当前精确 `InstallationBinding`，不可选择或重新绑定租户范围。

启动任何期望状态资产工作进程之前，Runtime 准备不可变依赖目录树。所得 `site-packages` 树以已验证资产、需求文件字节、Python ABI、Runtime 版本、安装器模式及 Runtime 配置档作为键，再以原子方式发布到 `environments/sha256/<environment-digest>`。并发安装复用同一就绪目录树。失败或部分准备会被移除，并报告稳定的期望状态失败 `dependency_prepare_failed`。拒绝资产 `requirements.txt` 中的 pip 控制选项，因为只有 Runtime 配置可以选择索引或可信主机。

依赖准入路径有一个有界历史 ABI 例外：九个明确的 `langbot-team` 归档身份携带精确原始 SHA-256 摘要，且使用 `langbot-plugin==0.6.1` 时，仅可在 `dedicated` 模式下使用 Runtime 拥有的 SDK **0.7.6**。解压前验证资产字节；归档、身份、需求、Runtime 版本或共享执行模式变化均无法通过普通 SDK 锁定验证。这不签发证书，也不改变 Core 放置资格，不在工作进程中安装旧 SDK。提升缓存模式版本，确保例外之前的依赖环境永不静默复用。

共享 Runtime 配置档中的工作进程通过 nsjail 启动，带策略拥有的 cgroup CPU、内存及 PID 限制，加文件/进程 rlimit。若 `require_hard_limits` 为 true，缺少 nsjail 或 cgroup v2 委托会使配置关闭式失败。Runtime 将每个工作进程 cgroup 嵌套在自身 cgroup 之下（`langbot-runtime/` 为自身进程，`langbot-plugin-workers/` 为沙箱），使容器内存限制及计量覆盖全部沙箱；工作进程子树上限为 Runtime cgroup 的 `memory.max` 减去 `LANGBOT_PLUGIN_RUNTIME_MEMORY_RESERVE_MB`（默认 2048）。
每个驻留工作进程尝试获得自己的 `worker-*/` 父目录，供 nsjail 的 `NSJAIL.<pid>` 叶节点使用。其分层 `memory.events` 在 nsjail 回收子进程并移除叶节点后保留 OOM kill 计数。专用工作进程继承 `oom_score_adj=1000`；认证共享工作进程保留 Runtime 的评分。
在私有 cgroup 命名空间中以 privileged 方式运行 Runtime 容器，永不 bind mount 宿主机 `/sys/fs/cgroup`：委托拒绝宿主根 cgroup，因为那里的沙箱逃逸一切容器限制。其依赖树在独立 nsjail 中准备，以只读方式挂载至工作进程。
共享配置档不加载资产 `.env` 文件。默认 `oss_dev` 配置档通过直接 pip 准备相同种类持久目录树，并将其加入直接工作进程的导入路径，同时保留本地开源开发的资产 `.env` 行为。POSIX 工作进程使用 stdio RPC。Windows 上 asyncio 无法同时支持所需子进程及管道行为，因此 Runtime 拥有工作进程，工作进程以单次使用注册能力反向连接回环 WebSocket 服务。
Runtime 等待此不可变配置档握手，再检查旧版插件状态。共享 Runtime 永不扫描、安装依赖或启动全局 `data/plugins` 目录树；仅应用/对账期望状态可启动安装工作进程。

响应结构：

```json
{ "seq_id": 1, "code": 0, "message": "success", "data": {}, "chunk_status": "continue" }
```

核心机制：

- `seq_id` 关联响应与请求。
- `context` 独立于插件控制的 `data` 携带可信租户/安装权限；在租户控制 action 上必需。
- 带 `action` 的消息是请求；带 `code` 的消息是响应。
- 双方均可在同一连接上发起请求。
- `Handler.call_action()` 等待一次响应。
- `Handler.call_action_generator()` 消费流式响应。
- 流发送 `chunk_status: "continue"` 分块，以 `"end"` 结束。
- 文件传输使用 `CommonAction.FILE_CHUNK`，16 KiB 分块 base64 编码，存储于 `data/temp/lbp/`。已认证的 Box INIT 对端可提供并确认 `file_chunk_256k: true`，使用固定 256 KiB 分块；插件通道及未确认发送方保留 16 KiB。客户端先准备更大接收限制再提供该能力，每次发送固定此次传输的分块长度。每个连接方向同一时间准入一个大文件分块通过编码与 ACK，确保并发传输不会在控制 action 之前排队大量大消息。其他 action 不获取此文件发送锁。等待此槽位消耗现有 ACK 超时预算。现有 action 准入及接收限制仍适用。
  新传输键是高熵不透明能力；接收器将每个能力持久绑定到其精确权限命名空间，因此后续读取可在 action 或 handler 结束后恢复此命名空间。显式当前上下文仍必须匹配，接收器永不扫描其他命名空间。旧版不透明基名仍受支持。拒绝绝对路径、分隔符、`..` 及不安全扩展名。
- 从 `/` 开始逐级遍历，不跟随链接，创建传输根并绑定至精确目录 inode，防止被替换组件重定向传输。禁止检查祖先目录但仍能到达根目录的部署（位于 `/vol2/@appshare/...` 下的 fnOS 应用、沙箱容器）仍可工作：只读打开被拒绝时仅以路径方式打开祖先目录，祖先完全不可访问的根在最深可达目录以 `O_NOFOLLOW` 绑定。此点以下所有组件、根描述符及所有后续操作维持相同无链接、仅相对路径保证；每次传输的漂移检查以相同方式重新识别已配置路径。

Action 枚举是协议契约：

- `CommonAction`
- `PluginToRuntimeAction`
- `RuntimeToPluginAction`
- `LangBotToRuntimeAction`
- `RuntimeToLangBotAction`
- `LangBotToBoxAction`

不要在这些枚举之外复制 action 字符串。

## Plugin Runtime

`lbp rt` 进入 `runtime/app.py::main()`，构建 `RuntimeApplication`。

运行时关系图：

```text
LangBot PluginRuntimeConnector
  ↔ control connection
  ↔ RuntimeApplication
  → PluginManager
  → PluginContainer(s)
  ↔ PluginConnectionHandler(s)
  ↔ plugin process(es)
```

重要模块：

- `runtime/app.py`：选择 stdio 或 WebSocket 控制传输，启动控制/调试服务，启动插件管理器任务。
- `runtime/context.py`：共享运行时上下文对象。
- `runtime/settings.py`：运行时设置，包括市场/cloud URL。
- `runtime/plugin/mgr.py`：插件发现、安装、依赖检查、启动、关闭、事件/工具/命令/RAG/页面分发。
- `runtime/plugin/container.py`：已加载插件包、manifest、组件容器、状态。
- `runtime/io/handlers/control.py`：LangBot 在 Runtime 上调用的 action。
- `runtime/io/handlers/plugin.py`：Runtime 在插件进程上调用的 action。
- `runtime/io/controllers/`：stdio/WebSocket 服务端及客户端控制器。
- `runtime/io/connections/`：传输专用连接实现。

Runtime 具有两个外部通道：

- **控制通道**：LangBot ↔ Runtime，默认为 stdio 或 `:5400/control/ws`。
- **调试通道**：插件开发进程 ↔ Runtime，默认为 WebSocket `:5401/plugin/debug/ws`。

已安装插件进程不使用共享调试 key 认证。每次启动子进程，Runtime 读取已安装的 `manifest.yaml`，签发绑定到该作者/名称的短期单次注册能力，并仅将此能力传给子进程。在请求 Host 设置前消费此能力，不可重放，且插件在初始化后必须保持相同 manifest 身份。Windows 上子进程接收显式环境允许列表，因此不会继承 Runtime 及 Box 控制密钥。

WebSocket 控制可在 `X-LangBot-Plugin-Runtime-Token` 握手请求头中使用高熵 `LANGBOT_PLUGIN_RUNTIME_CONTROL_TOKEN`。LangBot 与 Runtime 均未设置时 OSS 默认无控制令牌；若任一侧配置令牌，则双方必须使用相同值。调试服务则只接受经认证控制通道签发的工作区范围随机凭据。各工作区获得不同令牌，有效期两小时，`lbp run` 在 `X-LangBot-Plugin-Debug-Key` 握手请求头的会话中发送它。Windows 生产子进程改为在 `X-LangBot-Plugin-Registration-Capability` 中使用单次注册能力。实例范围的 `SET_RUNTIME_CONFIG` 握手及每 action 的安装绑定是传输认证后的授权隔离边界；两者均不能替代对端认证。

仅 OSS 的例外允许携带 `ActionContext` 的旧知识 `FILE_CHUNK` 回复：活跃已配置控制连接必须指向本地实例及已绑定工作区/代际，其安装能力必须精确匹配活跃已注册插件连接。忽略载荷范围。共享传输仍要求完整绑定；候选资产预传输验证绑定，不激活期望状态。即使多个 slot 使用同一进程，传输所有权及租户可见插件容器/日志路由仍限定为安装范围。

旧版 OSS 插件存于 `data/plugins/{author}__{name}` 下。Runtime 插件进程通常作为独立 Python 进程运行，并通过 stdio 或调试 WebSocket 反向连接。共享工作进程改用上述按摘要寻址的资产树及安装私有路径。共享工作进程内创建的 RPC 传输文件使用其私有可写 tmp 挂载；Supervisor 接受的文件存储在安装私有 Runtime 目录，并执行实例文件大小策略。

## Box Runtime

Runner 插件负责沙箱策略：启用、复用键插值、获取、绑定及显式文件导入/导出。Host 公开已认证资源 API（`get_box_status`、`list_boxes`、`acquire_box`）及绑定运行的操作（`bind_box`、`import_box_attachments`、`export_box_files`、`reply_files`）。Box Runtime 负责原子容量执行及容器复用/生命周期。无额外剩余容量时允许复用现有 Box。

[持久工作区存储](src/langbot_plugin/box/workspace_storage.py)将本地目录及操作员挂载卷与沙箱执行后端分离。Runtime 保留会话所有权、轮次释放及检查点协调。挂载供应商验证独占访问、挂载身份及原生配额。其 feature 名称必须在 INIT 与 status 中一致。挂载失败绝不选择本地存储。参见[存储契约](../dev-docs/review/box-architecture.md)及[供应商测试](tests/box/test_workspace_storage.py)。

传输载荷通过私有、绑定 inode 的暂存文件组装，仅在最后一个分块成功后通过不覆盖链接发布。持久所有者记录包含已发布载荷的设备/inode 身份，因此规范名称被替换时读取及删除关闭式失败。传输根假设没有以同一 Unix UID 运行的不可信进程能修改其目录：此类修改者可将已有所有权的 inode 重命名为无法知道的名称，不能安全恢复。SDK 将此情况报告为本地文件系统损坏，保留所有者权限，绝不视为清理成功或跨租户访问。

运行在原生沙箱工具或文件传输前绑定一个 Box。Host 不在启动 Runner 之前选择对话范围或预置附件。输入引用保留原始附件元数据；导入产生当前运行特有的路径。输出导出需要显式的规范化沙箱绝对文件路径列表，并返回限定当前运行的不透明句柄。仅创建文件不会投递附件。Core 在接受所选批次前验证它，随后仅移除接受的文件；未选择文件保持不变。清理警告携带于所返回 BoxFile 句柄中，不表示导出失败。Core、LocalAgent 和 SDK 必须同时升级：旧版无参数导出客户端与该选定路径契约不兼容。
`message.completed.file_ids` 将显式导出文件附加到流水线输出；智能体通过 `ctx.reply_files()` 显式发送，受事件回复权限限制。流水线包装器永不扫描 Box。绑定随运行结束而结束；可复用 Box 仍受 Runtime 空闲过期限制。旧版共享工作区文件在过期后保留；Runtime 拥有的网络工作区在后端成功停止后移除。进程及容器本地状态不保留。

Runtime 创建时分配新会话代际。命令或文件请求上的预期代际必须匹配活跃会话。已绑定命令永不创建缺失会话。已退役代际的清理不执行任何操作。

`lbp box` 进入 `box/server.py::main()`，通过 action RPC 提供 `BoxRuntime`。

Box 关系图：

```text
LangBot BoxService
  ↔ BoxRuntimeConnector
  ↔ BoxServerHandler
  → BoxRuntime
  → Backend session(s)
  → Docker/Podman, nsjail, E2B sandbox, or explicit unsafe host process
```

重要模块：

- `box/server.py`：CLI 入口、aiohttp WebSocket 路由、`BoxServerHandler` action 注册。
- `box/runtime.py`：会话生命周期、每会话锁、TTL 清理、命令执行及托管进程。显式网络模式分配 Runtime 拥有的工作区，接受资产引用而非宿主挂载，并在会话响应中掩码本地路径。INIT 确认该能力；Core 与 Runtime 必须同时升级。
- `box/artifact_cache.py`：工作区范围已验证包、原子只读发布、会话锁定引用及 Runtime 身份数据根下的容量/空闲 GC。
- `box/models.py`：通用 `BoxSpec`/只读挂载契约、执行结果、托管进程规范。
- `box/client.py`：LangBot 侧连接器/服务使用的 action RPC 客户端。
- `box/actions.py`：`LangBotToBoxAction` 枚举。
- `box/backend.py`：后端抽象及本地后端选择。
- `box/host_backend.py`：面向可信本地开发的显式非沙箱宿主进程后端。
- `box/nsjail_backend.py`：nsjail 后端。
- `box/e2b_backend.py`：E2B 后端。
- `skill_store.py`：通用技能包 CRUD、修订及只读资源助手；不启动或连接 Box。
- `box/security.py`：路径/安全辅助逻辑。

端口 `5410` 上默认 Box WebSocket 端点：

- `/rpc/ws`：action RPC 控制通道。
- `/v1/sessions/{session_id}/managed-process/ws`：旧版默认进程 stdio 中继。
- `/v1/sessions/{session_id}/managed-process/{process_id}/ws`：命名进程 stdio 中继。

技能存储在 `(instance, workspace)` 命名空间保存权威注册表。每次成功发布验证完整暂存目录树，计算一个 `sha256-tree-v1` 摘要，以原子方式安装不可变修订版本，之后才推进注册表指针。更新要求当前 `base_revision`；删除移除指针，同时为活跃或可恢复运行保留修订版本。此前可变包目录仅作为一次性在线升级导入来源。

`publication_inventory` 严格枚举当前注册及全部保留版本，用于离线 Core 导入，包括已删除注册。所有旧写入者必须停止；损坏或不安全来源导致中止，而非消失。`export_skill_publication` 及 `restore_skill_publication` 在可丢弃存储之间保留精确发布，不改变其目录树修订版本。
Core 可选数据库仓库使用这些助手进行临时 CRUD 及已验证的旧版执行缓存。数据库/网络模式下，智能体资源列表验证权威不可变 manifest，无 blob IO；内容读取仍在内存中验证完整归档字节，不恢复目录树。Core 私下在进程本地 32 MiB/256 条目的 LRU 中保留成功读取的不可变 ZIP 字节；这是保留缓存预算，不是进行中内存限制，不新增用户配置。每次读取重新检查数据库范围、代际、版本及 content-ref 元数据，再检查归档 SHA、完整 ZIP/CRC 及每文件 SHA。列表、激活及缓存读取不是源存储健康检查：经验证的缓存字节可以在来源不可用或损坏时存续。重启或驱逐后的冷读取重新获取及验证来源；数据库失败、访问撤销和缺失版本/content-ref 记录仍拒绝读取。Runtime 验证及 GC 不变。其数据库 CAS 拥有权威目录。

`PREPARE_ARTIFACT` action 接受通用 manifest/目录树摘要及已完成命名空间所有的归档传输。缓存命中仍要求可信当前工作区上下文及准入。`BoxSpec.artifact_mounts` 仅引用摘要；Runtime 将其解析到自身只读挂载，并保护至会话清理完成。不会解析 Core 路径或公开其缓存宿主路径。
显式网络模式下，Core 直接发送经授权的锁定引用用于原生执行。Runtime 缓存获取在任何用户命令开始前验证它们。带类型的缓存缺失/无效预检错误允许一次准备并重试；后端、超时、取消及会话故障永不允许重放。网络 INIT 显式确认该契约。Core 仍使用仅 Host 的准备接合点进行缓存恢复。草稿发布通过现有下载/文件分块协议请求 `directory_archive=true`。Runtime 在会话租约及执行锁下于内存创建有界 ZIP，无沙箱快照。完整替换草稿检查当前数据库修订版本及最终 CAS，无需读取或恢复旧包；保留历史与 `created_at`。网络 INIT 响应确认目录归档支持。限制及所有权见[运行时资产缓存](../dev-docs/BOX_ARTIFACT_CACHE.md)。

在旧版模式下，LangBot Core 将锁定修订组合为通用只读 `BoxMountSpec` 值。普通固定挂载的会话签名包含 `content_digest` 及 `manifest_path`；支持的摘要寻址包排除在签名之外。
摘要寻址包使用保留的 `/opt/langbot-artifacts/<digest>` 命名空间。Docker/Podman 预挂载只读缓存，在执行前原子填充已验证修订。缓存位于配置的 `box.local.host_root` 下、默认可写工作区之外，随会话移除。容器化 Box 必须以与宿主守护进程相同的绝对路径共享此根。E2B 在发布稳定摘要投影前封存并验证包。获取 Box 后可添加这些包，不替换会话。nsjail 独立应用每次执行的所有挂载。固定普通宿主挂载仍拒绝不兼容复用；冲突绝不隐式销毁现有会话。
不安全的宿主开发后端映射每次执行的路径，不声称文件系统隔离。缓存资产在 Box 内共享，与其工作区相同；版本锁定不是共享该 Box 的命令间隔离。Box 正常路径没有技能模型、CRUD API 或 `SKILL.md` 知识；只验证并挂载资产。基于复制的后端准备摘要专用暂存目录树，验证完整 manifest，在投影挂载路径之前发布，使部分传输或被移除文件的残留无法执行。Core 和 Box Runtime SDK 同步升级；Box 刻意拒绝退役的技能感知载荷字段，而非维持混合版本桥接。
沙箱会话及托管进程使用 `(instance, workspace, placement_generation)` 命名空间。已认证租户 RPC 推进单调代际隔离标记，取消进行中的较旧 RPC，退役较旧会话。托管进程中继握手在已认证请求头中携带工作区及代际；该代际一旦陈旧，已连接中继立即关闭。

绑定运行的工具调用经 Plugin Runtime 向 Box EXEC 传播范围限定的取消。取消清理使用原始请求范围，在重复取消或调用被撤销时仍保持有界。
取消活跃执行与命令超时一样会退役其沙箱；旧版共享工作区文件保留，而 Runtime 拥有的网络工作区仅在后端成功停止之后移除。容器本地文件及托管进程不保留。取消排队执行不影响活跃沙箱。清理失败使会话保持隔离，直到后续 acquire/delete 重试。
Docker 外部 UID 工作区清理使用已停止容器的不可变镜像在受限制助手中进行，保留守护进程用户命名空间。每次重试必须确认待处理助手已退役，才能移除工作区根目录。该路径要求 Docker 25+、镜像 Python 3 且没有声明镜像卷；拒绝或未映射所有权保留隔离，而非削弱隔离。
不确定的后端启动保留工作区并消耗容量。即使空闲过期禁用，Runtime 也带退避重试探测。仅在确认尝试从未启动或者已停止，并清理私有目录或持久启动标记后才释放槽位。重启无法证明消费者退出。
传输租约及活跃命令属于某次会话实例。迟到完成不能影响使用相同会话 ID 的替换实例。
运行 IO 清理仅接受一个范围组件，在现有会话中移除其 inbox、outbox 与临时快照，不创建替换会话。

没有受支持的 `python -m langbot_plugin.box` 入口；使用 `lbp box`。

Box 所有权跨重启保持稳定。`box/identity.py` 解析已配置或持久化的实例 ID，并持有本地所有权锁。启动清理只移除属于该 ID 的资源；RPC 初始化不能更改它。配置、部署持久化及共享守护进程升级要求见 [Box 实例身份](docs/box-instance-identity.md)。

## 平台计算计量

只有 `MeteredSandboxBackend` 能声明用量协议。它在启动前检查平台连接，并确认分配正以请求规格运行。E2B 声明版本 1。托管 OpenSandbox 使用版本 2，带签名账户绑定及每事件显式供应商。引导前验证镜像、所有权标记、运行状态、整数 vCPU 及内存。每次规格检查先在只读 cgroup v1 或 v2 挂载匹配 execd 自身 group 时，通过 execd 文件 API 读取当前硬限制。缺失或不确定限制回退至供应商指标。已确认规格不匹配立即失败。检查之间不缓存限制。恢复后 Box 再次检查网络策略。
`box/managed_recovery.py` 对每次尝试封存其原始供应商。它保留旧日志路径，以 E2B 读取早期收据。恢复在删除实例前检查供应商所有权，切换后端后也是如此。自托管 OpenSandbox 账户不能接受 Cloud 授权。

`box/usage.py` 仅为带版本的临时平台会话创建 `SessionMeter`。复用过程中保留原始配置修订。每个检查点提交截至最后确认时间戳的整数秒数。暂停及停止一次性向上取整剩余小数部分。恢复在确认后重置时间原点，保持相同事件序列。会话锁保护确认及持久 outbox 提交。失败写入保留游标原位。Core 将现有事件 ID 及资源字段转发至 Space，由其应用价格、最低收费及账本去重。

对于托管 OpenSandbox，每条收据还携带分配的 `session_generation` 及 `cumulative_active_ms`。Box 在把累计总量向上取整到毫秒前求和已确认区间。每次成功 outbox 提交同时推进窗口索引及累计总量。Space 对照该代际已结算的最高累计量收取差额。
暂停的分配保留其全局内存预留，直到确认移除。保留限制是 `limits.opensandbox_pause_ttl_sec`（默认 120），自暂停时计时，独立于整个 Runtime 的 `session_ttl_sec`，后者限制运行空闲时间。显式、更短的每会话 `idle_ttl_sec` 或容量回收可以提前终止它。暂停前，后端延长供应商租约以覆盖保留期。

托管 OpenSandbox 文件可比计算存续更久。Core 将 `assistant` 保留给其助手服务（包括网络关闭轮次）；智能体 `global` 文件永不参与助手重置。Box 从实例、工作区及逻辑会话推导卷所有权，独立于放置及网络模式。锁定 runtime 数据目录下的 SQLite 租约日志记录槽位、最后使用及供应商恢复收据。删除等待确认写入者消失。清理失败保留其预留。存储不计量；计算仍通过单位准入及供应商恢复。
保留为尽力而为：工作区或节点预留满时，对最近最少使用且无活跃写入者的租约隔离并删除，以腾出空间；删除失败则保留其预留，由回收器处理。

### 供应托管文件池（Linux Docker 供应商）

在单个 Box 节点上每槽位使用一个 4096 MiB ext4 loop 文件系统。这样无需父磁盘 ext4 project quota 即可执行 ENOSPC。默认 64 GiB 池预留 16 个槽位，在目标宿主机 161 GiB 可用容量中为宿主及容器层保留约 97 GiB。每个工作区最多预留十个槽位。为每个 Runtime 供应专用池；跨重启共同保留其租约日志。

1. 对从零到 `node_disk_quota_mb / 4096 - 1` 的每个索引，创建新的 Docker 本地卷 `langbot-slot-<index>` 及空 4096 MiB 镜像（在新文件上运行 `fallocate -l 4G`）。使用 `mkfs.ext4 -m 0` 格式化该镜像。
2. 用 `loop,nodev,nosuid` 将镜像挂载到空本地卷的 `docker volume inspect --format '{{.Mountpoint}}'` 目录。将此文件系统 bind mount 到 Box 内的 `$LANGBOT_MANAGED_WORKSPACE_POOL/langbot-slot-<index>`。持久化挂载，并使其先于 Box 启动。只有 Box 能看到该池；其既不需要 Docker 访问权限，也不需要挂载权限。不把日志或任何管理文件放到槽位文件系统上。
3. Box 请求带 `create_if_not_exists=false` 的 PVC，将新租约子目录用作 `sub_path`；Docker 仅将该目录挂载到 `/workspace`。Box 在用户命令运行前验证挂载设备/inode。过期移除租约目录；空的底层文件系统留在池中。

## 后端选择

Runtime 选择 `BaseSandboxBackend`，通过 `for_workspace` 路由可信工作区。现有后端默认使用相同实例，不返回额外状态字段。仅显式选择的供应商无法参与自动选择。范围限定的探测绕过共享状态缓存。复用时 Runtime 将后端解析的镜像与正在运行的镜像比较。
每个后端报告其可执行的资源限制。Docker 检查 CPU 设置，nsjail 检查 cgroup 委托。创建与复用采用相同的 `session_spec` 规则。托管命令需要余量时 E2B 延长供应商租约，同时保留 Runtime 原始空闲截止时间。

`VolumeSandboxBackend` 将供应商绑定到它接受的存储句柄。Runtime 在启动写入者或重置存储前检查该绑定，保持所有者锁，并在删除前停止活跃写入者。后端通过自身服务或卷驱动负责附加、恢复及删除。本地 bind mount 及托管 E2B 准入保留现有生命周期。

Box 可通过多个沙箱后端执行：

- 通过本地 CLI 后端路径使用 Docker/Podman。
- nsjail 用于本地 Linux 沙箱。
- E2B 用于远程云沙箱。
- OpenSandbox 用于显式选择的远程会话。只有 Box Runtime 读取其服务 key 文件及解析镜像。可选 SDK 流式传输有界命令输出。新沙箱设置 `EXECD_API_GRACE_SHUTDOWN=0s` 移除 execd 命令后延迟。Box 在执行前应用静态网络策略，且仍将前台流完整读取至 EOF。
  每个工作区配置档在重新读取 key 文件后复用 SDK 连接设置及 TLS 上下文。每个 SDK 资源拥有自己的传输。沙箱客户端在启动及操作期间对可重试请求使用较短初始退避。管理客户端保留默认重试策略。命令执行前仍进行就绪及出站验证。
  同一 Runtime 中对同一服务的调用可以并发运行。对于容器移除期间使对端流停滞的 Docker 部署，普通移除最多等待当前数据调用 500 ms，入站数据调用最多等待活跃移除一秒。这些是有界调度提示。绝不重放命令、阻塞热暂停或延迟中断会话的 kill。
  超时、取消及中断流退役沙箱。供应商租约限制崩溃后的孤儿生命周期。
  传输在命令用户工作区之外暂存字节，并使用与本地 Box 相同的描述符相对助手。单文件传输仅发送该方向需要的函数。已验证资产以 root 所有的只读目录树原子发布。
  使用 `workspace_storage.provider=opensandbox` 且进程级显式启用 `LANGBOT_OPENSANDBOX_DOCKER_VOLUMES=1` 时，Box 为每个持久所有者供应一个 Docker 卷。OpenSandbox 将此现有 PVC 附加至 `/workspace`，没有创建或移除权限。私有 `.opensandbox` 收据记录其随机所有权标签及放置位置。
  缺失、不匹配或已附加的卷阻止替换及删除。启动未确认时，保留收据，并在任何手动对账前检查相关 OpenSandbox 创建与 Docker 消费者。重置再次验证所有者，仅移除已分离的卷。
  替代方案 `LANGBOT_OPENSANDBOX_STORAGE=snapshot` 在 Box 上保存带版本的收据，并仅使用生命周期 API。唯一尝试 ID 防止不确定创建后的重放。丢弃上一快照前，将检查点与来源及尝试匹配。暂停容器保留源镜像直至消失。CPU 或内存变化要求全新恢复。Runtime 永不恢复已中断执行。
  Runtime 在提交前记录快照尝试，持久化已验证 Ready 检查点，然后一同记录释放及成功清理。清理失败时新检查点及旧引用仍可用于对账。暂停写入者在续期期间过期时可从已验证快照恢复。不确定的续期失败会向上传播。所有权未知或无检查点的缺失沙箱阻止恢复。
  可选工作区路由文件在启动时读取。Host 控制的探测使用可信工作区 ID，并绕过共享检测缓存。Runner 载荷不能提供端点、key 或任意镜像。
- 为显式选择启用的可信本地开发提供无沙箱隔离宿主进程。

LangBot 在初始化期间发送 Box 配置。后端选择由 LangBot 的 `box.backend` 配置（`local`、`docker`、`nsjail`、`e2b`、`opensandbox`、`host`）及 Box Runtime 的后端可用性探测控制。`host` 永不被自动选择，不参与 `local` 回退。

误报「无后端」通常意味着 Docker 存在但用户无法访问 Docker socket。容器内 nsjail 若要求硬内存/PID/CPU 执行，则 cgroup v2 限制需要宿主 cgroup 命名空间。

## Core 与 SDK 协同开发

更改共享契约时：

1. 在同一分支修改 `sdk/` 及 Core 桥接层。
2. 从仓库根目录运行 `uv sync --dev` 安装 Core 及其可编辑本地 SDK。
3. 使用 `uv run main.py`、`uv run lbp rt` 或 `uv run lbp box` 运行 Core 及其运行时。
4. 验证精确变更的路径：插件 stdio、插件 WebSocket、`lbp run`、Plugin Runtime 或 Box Runtime。

实例范围 Runtime 握手及完整 `InstallationBinding` 要求 Core 与 Runtime 能力协同。独立部署的 Runtime 必须安装匹配检出目录或兼容已发布 SDK；Core 本地源码不会升级另一个进程的环境。独立插件环境保留其声明的 SDK 支持。独立 Core PyPI 包仍受 `RELEASING.md` 的发布门槛约束。

SDK 的 `AGENTS.md` 保留简短命令清单；本文件保留结构地图。

## 设计取向

- 保持面向插件作者的 SDK API 稳定且显式。
- 将 action 枚举及 Pydantic 模型视为跨进程 API 契约。
- 将运行时进程管理与 LangBot 产品逻辑分离。
- 将 Box 限定于通用沙箱/会话/挂载语义；技能策略及包编排属于 LangBot Core。
- 更改运行时边界时优先测试协议形状及黑盒 CLI 行为。
