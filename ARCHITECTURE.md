# 架构

本文是 LangBot 各组成部分的地图。它特意比功能指南更稳定、比 README 更具体：需要改变行为时，从这里开始，再沿文件引用深入代码。

智能体专用工作规则见 `AGENTS.md`。插件运行时及 Box 运行时的实现细节另见 SDK 架构图 [`sdk/ARCHITECTURE.md`](sdk/ARCHITECTURE.md)。

## LangBot 是什么

LangBot 是一个开源的生产级 IM 机器人构建平台，由 LLM、智能体、RAG、插件、MCP 工具及 Web 管理面板提供支持。

运行时，一个 LangBot 进程负责：

- 位于 `:5300` 的 Quart/Hypercorn HTTP 服务及构建好的 Web UI；
- Discord、Telegram、Slack、WeChat、QQ、WeCom、Lark、DingTalk、KOOK、LINE、Satori、Matrix 及 HTTP/WebSocket 机器人等消息平台适配器；
- 将入站平台消息转换为 LLM、工具、插件工作与回复的流水线引擎；
- 持久化、存储、向量数据库、遥测、监控及配置管理器；
- 插件 SDK（`sdk/`，包名 `langbot-plugin`）提供的 Plugin Runtime 及 Box Runtime 的桥接层；
- 位于 `/mcp` 的 MCP 服务，公开服务层中精选的面向智能体的子集。

## 仓库边界

LangBot 是一个各部分独立发布的单体仓库。

- `LangBot/` 是主产品：后端、Web UI、平台适配器、流水线引擎、HTTP API、MCP 服务、RAG、持久化、技能集成及与运行时通信的桥接代码。
- `LangBot/plugins/` 包含官方插件目录（`Runner/`、`KnowledgeEngine/`、`misc/`）。源码共用当前检出目录；每个插件仍保留独立测试、依赖、版本管理、打包及市场发布。Core wheel、sdist、Docker 上下文、发行 ZIP 和 fnOS 包均排除该目录。参见 `plugins/RELEASING.md` 和 `plugins/MIGRATION.md`。
- `LangBot/sdk/` 以 `langbot-plugin` 独立发布到 PyPI（标签 `sdk/vX.Y.Z`，无 GitHub Release）。Core 的 `uv` 源把精确的包依赖版本映射到可编辑的 `sdk/`；源码检出、Docker、发行 ZIP 及 fnOS 使用该协同源码。独立 Core wheel 不含 SDK 代码，保留 PyPI 已发布依赖。SDK 包含插件开发者 API、共享实体、`lbp`、Plugin Runtime（`lbp rt`）及 Box Runtime（`lbp box`）。参见 `sdk/RELEASING.md`。它从归档的 `langbot-app/langbot-plugin-sdk` 仓库 v0.7.24 导入（`sdk/SOURCE.json`）。
- [`langbot-cli`](https://github.com/langbot-app/langbot-cli) 是独立发布的 `lbctl` 客户端，通过 HTTP Service API 管理运行中的工作区；不属于 LangBot 服务端或 SDK 的 `lbp` CLI。
- 插件从 `langbot_plugin.*` 导入 SDK API；LangBot 主进程也导入该包的共享实体及运行时协议。

如果变更修改 SDK 实体、组件 API、action 协议、`lbp rt` 或 `lbp box`，应在同一 PR 中修改 `sdk/` 与 Core 桥接层，在 `sdk/` 中运行 SDK 测试，并通过标准根目录 `uv sync` 测试 Core。源码部署可立即使用协同变更；发布独立 Core PyPI 包仍要求对应 SDK 版本发布及 Core 版本锁定。独立部署的运行时和插件保留自己的安装及兼容性要求。

## 启动路径

进程入口简短并分层：

1. `main.py` 委托给 `langbot.__main__.main()`。
2. `src/langbot/__main__.py` 解析 `--standalone-runtime`、`--standalone-box` 和 `--debug`，检查依赖、生成缺失配置和数据文件，调用 `pkg.core.boot.main()`。
3. `pkg/core/boot.py` 依次执行启动阶段：`LoadConfigStage`、`GenKeysStage`、`SetupLoggerStage`、`BuildAppStage`、`ShowNotesStage`。
4. `BuildAppStage` 连接管理器、服务、运行时连接器及控制器，构造 `Application` 对象。
5. `Application.run()` 启动平台管理器、查询控制器、HTTP 控制器、遥测与清理循环及插件初始化。

核心运行时对象是 `pkg/core/app.py::Application`。它是长期存活管理器的服务定位器。这并不优雅，但它是当前架构中心；大多数子系统接收 `ap: Application` 并通过它协作。

## 顶层布局

```text
LangBot/
├── main.py                         # Entrypoint shim
├── pyproject.toml                  # Python package, deps, local SDK source
├── src/langbot/
│   ├── __main__.py                 # CLI entrypoint and boot handoff
│   ├── pkg/
│   │   ├── core/                   # Application, boot stages, task manager
│   │   ├── api/                    # HTTP API + MCP server mount
│   │   ├── platform/               # IM adapters and runtime bot manager
│   │   ├── pipeline/               # Message routing and pipeline stages
│   │   ├── provider/               # Model providers and Host-owned tools
│   │   ├── agent/                  # Agent/Runner orchestration and run state
│   │   ├── workflow/               # Workflow processor engine (graph, flow walker, steps)
│   │   ├── schedule/               # Scheduled tasks and chat reminders
│   │   ├── plugin/                 # LangBot-side Plugin Runtime connector/handler
│   │   ├── box/                    # LangBot-side Box service/connector
│   │   ├── skill/                  # Skill metadata/activation integration
│   │   ├── rag/ , vector/          # Knowledge-base and vector DB integration
│   │   ├── persistence/            # SQLAlchemy/SQLModel and Alembic migrations
│   │   ├── storage/                # Local/S3 file storage abstraction
│   │   └── config/, entity/, utils/, telemetry/, survey/
│   ├── libs/                       # Vendored third-party platform SDKs
│   └── templates/                  # Default config and component metadata
├── web/                            # Vite + React Router + shadcn/ui + Tailwind SPA
├── docker/                         # Deployment manifests
├── skills/                         # In-repo agent skills, single source of truth
└── tests/                          # Unit/integration/e2e/manual tests
```

## 运行时关系图

最实用的理解模型是下图：

```text
Platform adapter
  → RuntimeBot
  → MessageAggregator
  → QueryPool
  → Controller
  → RuntimePipeline
  → PipelineStage chain
  → Runner orchestrator / ToolManager / PluginRuntimeConnector / BoxService
  → response via adapter
```

HTTP 与 MCP 接口是通往同一服务层的并行入口：

```text
HTTP client / Web UI
  → Quart route group
  → api/http/service/*
  → Application managers / persistence / runtime connectors

MCP client
  → /mcp mount
  → api/mcp/server.py tools
  → the same service layer directly
```

## 消息流

入站平台消息通过适配器专用 SDK 回调进入。共同路径如下：

1. `pkg/platform/sources/` 下的平台适配器将平台专用事件转换为 SDK 消息/事件实体。
2. `pkg/platform/botmgr.py` 的 `RuntimeBot` 选择路由，创建入口 `Query`，绑定机器人消息策略并触发 `*MessageReceived`。随后匹配并直接运行插件命令；其他消息则丢弃、推送至 webhook、交给智能体或工作流，或者发送到聊天（流水线）的消息聚合器。参见[机器人消息策略与消息生命周期](dev-docs/architecture/message-policy.md)。
3. `MessageAggregator` 批量处理与规范化消息，再将 `Query` 加入 `QueryPool`。
4. `pkg/pipeline/controller.py` 的 `Controller` 根据全局流水线并发与每会话并发限制选择查询。
5. `pkg/pipeline/pipelinemgr.py` 的 `RuntimePipeline` 使用支持生成器阶段的责任链式执行器运行配置的流水线阶段。
6. 聊天阶段发出插件事件，并将当前查询投影到 Runner Host 编排器中。选定插件 Runner 返回流式或最终结果，Host 负责授权、工具、遥测与对话历史。
7. 输出阶段通过原平台适配器发回文本、卡片、分块、文件或错误通知。

流水线组件通过装饰器与包导入副作用注册。添加新阶段、加载器、运行器或适配器时，应检查相应预注册机制，而非另造第二套注册表。

## 工作流

工作流是一种处理器，与聊天（流水线）、智能体及插件事件处理器并列。图中每个触发器（消息、命令、平台事件、定时任务、webhook）有一个开始步骤；`Bot.event_bindings` 将消息与平台事件路由至工作区拥有的工作流（`target_type: workflow`），命令、定时任务及 webhook 可直接启动工作流。`WorkflowService`（`api/http/service/workflow.py`）运行 `workflow/flow.py`，沿一个路径（分支、循环、延迟）执行，仅通过 Execution API（`api/application/workflow_operations.py`）访问 LangBot。运行、步骤、版本及数据表都持久化保存；监控中运行显示为来源 `workflow`，还显示在进行中任务栏、日志及遥测中。手动 HTTP/MCP 测试运行需要运行操作权限，收集回复但不通过机器人发送。参见 `dev-docs/architecture/workflow-system.md`。

## 平台层

平台代码在 `pkg/platform/` 下。

- `botmgr.py` 负责运行时机器人、路由规则、事件日志、webhook 推送及适配器生命周期。
- 机器人保存 `message_policy`（触发、安全、通用输出和插件启用；路由可覆盖它），在 `event_bindings` 保存互斥的智能体/流水线/工作流路由，在 `plugin_processors` 保存独立插件订阅（`processor_uuid`、`enabled`）。订阅解析已安装 Runner 的事件模式，并与主路由并行扇出。配置、状态、调试及运行日志属于可复用的处理器实例。
- `sources/` 包含适配器实现。每个适配器继承 SDK 的 `langbot_plugin.api.definition.abstract.platform.adapter.AbstractMessagePlatformAdapter`。
- `MessageChain`、`Image`、`At`、`Voice` 等平台实体与事件来自 SDK（`sdk/`、`langbot_plugin`），而非 Core。
- `pkg/platform/image_urls.py` 在经授权的监控/历史响应中及 Host 模型尝试之前更新图片引用，无需下载。共享资源 URL 目录将更新后的 URL 持久化在稳定引用背后。`adapters/aiocqhttp/image_urls.py` 中 OneBot 连接本地状态延迟识别实现，并复用 NapCat 凭据直至所返回 TTL 到期。其他实现当 URL 创建或最后成功检查已至少 30 分钟时，使用标准 `get_msg`。URL 可跨工作区共享；机器人归属检查、凭据、原始消息身份仍限定在其连接范围内。

平台层应在外部平台 API 与 LangBot 共享消息/事件模型之间进行转换。不应包含 LLM 供应商或流水线业务逻辑。

## 流水线层

流水线代码在 `pkg/pipeline/` 下。

重要组成：

- `pool.py::QueryPool` 保存待处理查询及缓存的进行中查询，用于向后兼容的插件调用。
- `controller.py::Controller` 调度查询处理并执行并发限制。
- `pipelinemgr.py::RuntimePipeline` 将数据库中的流水线配置实例化为运行时阶段链。
- `process/handlers/chat.py::ChatMessageHandler` 是主要的 LLM 对话处理器。
- 阶段族包含响应规则、封禁会话、内容过滤器、预处理器、速率限制、消息截断、长文本处理、响应回传及包装器。响应规则、访问控制、过滤、速率限制、长文本及响应回传委托给共享的 `pkg/message_policy/` 运行时，使智能体与命令投递应用相同机器人策略。
- 流水线在用户界面文本中称为 **Chat**（聊天）；标识符保留 `pipeline`。

流水线由配置驱动。优先添加阶段或扩展现有阶段族，而非在平台适配器中硬编码行为。

## 智能体、供应商、RAG 与工具

智能体编排位于 `pkg/agent/`；模型供应商和工具位于 `pkg/provider/`。

- `modelmgr/` 管理已配置的模型供应商及请求器。
- `pkg/agent/runner/` 发现插件 Runner 组件、解析绑定、构建运行范围的上下文与资源，并记录执行状态。
- `tools/toolmgr.py` 聚合原生工具、插件工具、外部 MCP 服务以及技能编写工具。
- `tools/loaders/mcp.py` 是 MCP 客户端侧：LangBot 为智能体工具连接的外部 MCP 服务。
- RAG 分布在 `pkg/rag/`、`pkg/vector/`、模型服务及插件 KnowledgeEngine action 中。

不要将 LangBot MCP 客户端与它自己位于 `/mcp` 的 MCP 服务混淆；它们是不同接口。

## 插件系统

插件系统跨越仓库边界。

本仓库中：

- `pkg/plugin/connector.py` 通过 stdio 或 WebSocket 将 LangBot 连接到 Plugin Runtime。
- `pkg/plugin/handler.py` 向运行时公开 LangBot action，并调用运行时 action 进行插件操作。
- `pkg/provider/tools/loaders/plugin.py` 向 LLM 运行器公开插件 Tool 组件。
- EventListener 钩子是机器人消息生命周期钩子：`RuntimeBot` 发出 `*MessageReceived` / `*CommandSent` 及平台通知；聊天阶段与智能体投递发出普通消息及响应事件，仅聊天发出提示词处理事件。插件通过 `message_policy.plugins` 按机器人启用。
- Webhook 组件是公开入口：`api/http/controller/groups/plugin_webhooks.py` 无需认证地提供 `/plugins/webhooks/<installation_uuid>/<name>[/<path>]`，从连接器的期望状态投影解析工作区（永不取请求头，与 `/bots/<bot_uuid>` 相同），通过 `webhook_request` 在该安装绑定及租户范围内转发原始请求（≤1 MiB，不含 `Cookie`）。`pkg/plugin/webhook_ingress.py` 负责每安装准入及响应头策略：插件响应与 WebUI 共享 origin，因此始终携带沙箱 CSP。插件负责验证调用方。URL 由 `plugin.webhooks` 操作列出（HTTP、MCP、助手、插件、lbctl）。
- [认证插件策略](dev-docs/architecture/certified-plugins.md)定义 Core 的归档事实、准入和租户日志可见性边界；SDK 仍负责证书验证。

在 `sdk/` 中：

- `src/langbot_plugin/api/` 定义 `BasePlugin`、组件基类、消息/事件实体、上下文、代理及 manifest。
- `src/langbot_plugin/runtime/` 实现 `lbp rt`、插件发现、依赖安装、进程启动及控制/调试连接。
- `src/langbot_plugin/entities/io/` 定义 LangBot、运行时及插件进程共享的 action 协议。

Plugin Runtime 支持 stdio 与 WebSocket 控制传输。本地直接运行 LangBot 时，在包括 Windows 的每种操作系统上通过 stdio 启动运行时。容器化/独立部署使用 `plugin.runtime_ws_url` 与 `--standalone-runtime` 通过 WebSocket 连接。

## Box Runtime 与技能

Core 负责工作区设置、权益投影、保留及传输限制，以及轮次归属。Core 通过 `pkg/box/config.py` 读取部署策略，通过 `pkg/box/settings.py` 读取工作区设置。Box Runtime 在 INIT 期间声明能力，并执行物理容量、进程限制和文件系统边界。

Runner 插件选择沙箱启用、复用键插值、获取、绑定及显式文件导入/导出。Host 公开经认证的资源 API（`get_box_status`、`list_boxes`、`acquire_box`）及绑定运行的操作（`bind_box`、`import_box_attachments`、`export_box_files`、`reply_files`）。Box Runtime 负责后端生命周期，并在获取时以原子方式执行容量限制。没有额外容量剩余时，仍可复用现有 Box。

运行在使用原生沙箱工具或文件传输前绑定一个 Box。Host 不会在启动 Runner 之前选择对话范围或预置附件。输入引用保留原始附件元数据；导入会产生当前运行独有的路径。输出导出要求显式、规范化的沙箱绝对文件路径，并返回限定于该运行的不透明句柄。选中文件在注册前作为一个批次验证；导出成功仅移除所选文件，清理失败仅产生警告，保留已接受的句柄。单纯写入 outbox 文件不会投递文件。Core 与 Plugin Runtime 必须提供选定路径 API；LocalAgent CI 针对最新稳定已发布 SDK 验证此契约。
`message.completed.file_ids` 将显式导出的文件附加到流水线输出；智能体通过 `ctx.reply_files()` 显式发送，受事件回复权限限制。流水线包装器绝不扫描 Box。绑定随运行结束；可复用 Box 仍受 Runtime 空闲过期策略约束。旧版共享工作区文件在过期后仍保留。
显式网络模式下，Runtime 拥有工作区，并在后端停止后移除；可复用会话文件仅在该会话内存在。
网络运行绑定 Runtime 会话代际。外部删除、TTL 过期与无关替换隔离执行与文件传输，即使 Box ID 被复用也是如此。过期清理不影响替换实例。
只有可信 Runtime 的 `command_timeout` 退役才允许尚未关闭的运行恢复绑定。Runtime 在创建或返回所记录的后继实例前检查已退役代际与工作区放置位置。Core 在采用该代际前重新检查运行、放置位置、Box ID、后端及配置修订版本。因这种退役在执行前被拒绝的命令可重试一次。超时命令及结果未知的命令绝不自动重放。
Box 是可选的沙箱子系统，供原生执行工具、stdio MCP 服务、智能体侧技能编写及托管进程使用。技能存储与只读访问属于 Core 职责，无 Box 时仍可用。Core 与 Box 仅通过经认证的 RPC 通信；Core 永不与 Box 共享文件系统，也不支持用户宿主机挂载。

本仓库中：

- `pkg/box/service.py` 是面向应用的门面，提供执行、会话、托管进程、状态、重连与沙箱配置档。
- `pkg/box/backend_policy.py` 应用部署默认值并检查选定工作区的 Runtime 能力。助手与私有智能体操作共享存储策略，涵盖后端兼容性、SDK 支持及挂载要求。冲突的存储能力声明会阻止获取及退役。Core 保持对授权及 Cloud 准入的控制。Runner 保持原有 Box 调用。
- `pkg/box/billing.py` 检查平台出资计算所需的 Runtime 计费协议、余额和定价修订。它向 Space 报告已确认的时间窗口，仅确认已接受的批次。后端策略将签名连接映射为供应商专用选项。工作区及部署凭据不产生平台用量事件。每个 Cloud 会话仍需要新的准入授权。E2B 使用原有用量协议。托管 OpenSandbox 对照 Box 部署验证签名账户绑定，并只接受平台出资。Runner 不可提供连接、计费修订版本或凭据。
- BoxService 内部的 `prepare_skill_artifact` 接合点检查锁定的仓库发布版本，并通过经认证的 RPC 准备 Runtime 自己的已验证缓存。每次执行根据已授权的运行锁定引用组合资产引用；用户执行载荷不能选择缓存摘要或宿主机挂载。参见[运行时资产缓存](dev-docs/BOX_ARTIFACT_CACHE.md)。
- [Outbox 导出失败](dev-docs/BOX_OUTBOX_EXPORT.md)描述有界读取、权限回退及 Runner 接受后的清理。
- `pkg/box/connector.py` 在 Core 启动 Box Runtime 时（Windows、Linux、macOS 相同）通过 stdio 连接；在 Docker、`--standalone-box` 或显式 `box.runtime.endpoint` 情况下通过 WebSocket 连接。该规则通过 `ManagedRuntimeConnector.select_runtime_transport()` 与 Plugin Runtime 连接器共享。
- Core 启动的 Box 子进程接收稳定的 `LANGBOT_BOX_INSTANCE_ID`：依次取显式 `box.instance_id`、环境变量覆盖值、Core 实例 UUID。独立 Box 的身份在 RPC 初始化前确定；启动时用 `--instance-id` 或 `LANGBOT_BOX_INSTANCE_ID` 配置，或通过 `LANGBOT_BOX_DATA_DIR` 持久化自动生成的身份。Box Runtime 负责 `LANGBOT_BOX_DATA_DIR` 下的私有工作区、资产缓存及 Docker 资产投影。各部署都需要自己的数据目录及身份。运行时持有身份锁，因此 Kubernetes 使用 Recreate 而不是在滚动部署时让两个所有者重叠运行。INIT 不可重新分配 Box 所有权。
- `pkg/provider/tools/loaders/native.py` 是 Core 编排接合点：技能加载器为执行提供锁定的资产引用，所有原生工作区文件工具（`read`/`write`/`edit`/`glob`/`grep`）都在 Box 中执行。`mcp_stdio.py` 与依赖执行的工具取决于 Box 可用性。
- `pkg/skill/repository.py` 是文件系统或数据库持久化的隔离工作区边界。数据库目录及保留版本位于 `skill_registry`/`skill_versions`；包字节使用共享数据库/命名 S3 的 `pkg/storage/content.py` 存储。元数据及资源读取不生成持久本地缓存，并通过 RPC 向 Box 发送精确发布版本。更新在与版本/内容写入相同的租户事务中使用数据库 `base_revision` CAS。文件系统后端保留 SDK `SkillStore` 行为。参见[技能持久化](dev-docs/SKILL_PERSISTENCE.md)。
- `pkg/skill/manager.py` 缓存 Core 仓库目录，用于渐进式披露。激活及只读资源工具不需要 Box；脚本执行及工作区变更仍需要。

沙箱会话、Runtime 拥有的私有工作区以及托管进程均限定于代际。LangBot 在 MCP stdio 中继连接前验证当前执行绑定，并在经认证的请求头中发送工作区/代际绑定，因此放置切换会退役旧进程并关闭已连接中继。

在 `sdk/` 中：

- `src/langbot_plugin/box/server.py` 实现 `lbp box` 及 `:5410` 的 WebSocket 端点。
- `src/langbot_plugin/box/runtime.py` 负责沙箱会话、Runtime 私有工作区、资产缓存挂载、配额及托管进程。
- `backend.py`、`nsjail_backend.py`、`e2b_backend.py` 及 `opensandbox_backend.py` 实现沙箱后端。OpenSandbox 使用 Runtime 管理的连接设置。助手及私有智能体工作区可使用 Docker 命名卷或远程生命周期 API 快照。只有 Box 为可信工作区解析服务账户与镜像。网络策略及存储能力经 Box RPC 传递。
- `src/langbot_plugin/skill_store.py` 由 Core 使用，而非 Box。激活将运行首次修订版本锁定在 Host 拥有的运行账本元数据中；指令、资源读取、执行挂载及修订范围的依赖状态均使用该精确发布版本。新运行刷新工作区目录并解析当前修订版本，忽略旧对话激活状态。活跃已授权运行中遗失的内存锁定引用从其账本重载。Core 进程重启后，已过期的运行会话不能调用工具：Host 拒绝它们，而非悄悄解析新版本。这并不增加自动运行恢复。Core 只挂载已激活且已授权的技能。已发布目录树绝不成为智能体的写入目标：编写发生在工作区草稿中，显式注册/更新以原子方式发布下一修订版本。Core 将已授权的内容摘要转为通用只读资产引用；Box 不理解技能名称、元数据、修订版本、文件或 CRUD。

技能执行路径包含发布摘要（`/opt/langbot-artifacts/<digest>`）。Docker 创建 Box 时挂载只读缓存，并在执行前以原子方式添加已验证包；E2B 在发布稳定投影之前封存并验证私有暂存副本。nsjail 在每次执行的独立命名空间内应用所请求的挂载。因此，获取 Box 后激活技能不会重建会话或停止其托管进程。

共享 Box 仍是工作区文件系统共享边界：其中的命令可看到此前已物化的包。运行锁定防止修订版本切换，并不是同一 Box 中互不信任程序之间的访问隔离。使用包相对脚本路径或激活返回的路径。Core 工具将旧版 `/workspace/.skills/<name>` 命令路径转换为该运行的摘要路径，但不重写脚本内嵌路径。已发布包保持只读；输出应使用可写草稿和现有的每运行 outbox。

技能存储使用 `skills.root`。Box 执行配置位于 `box:` 下：`box.enabled`、`box.backend`、`box.runtime.endpoint` 及 `box.local.*`。连接外部启动的 Box Runtime 时，用 `--standalone-box` 启动 LangBot。

Box 仅在网络私有工作区模式下运行，不要求任何 Core/Box 共享文件系统或用户宿主机挂载。弃用键（`file_transfer_mode`、`workspace_mode`、`local_mounts` 及 `local.{host_root,default_workspace,allowed_mount_roots,skills_root}`）在升级时记录警告并忽略。Runtime 必须在 INIT 时确认支持网络工作区。草稿注册将 Box 内有界且不含链接的目录归档，通过经认证的文件协议下载，再使用现有修订 CAS 验证并发布一次。运行结束仅通过 Runtime 移除该运行的 inbox、outbox 和快照；草稿及其他运行保留。全新安装默认值及离线旧版导入在启动时按持久化契约进行选择。

## HTTP API、Web UI 与 MCP 服务

[Application API 基础](dev-docs/architecture/application-api.md)提供有版本的工作区及执行上下文操作，用于未来的消费者接入。现有 HTTP/MCP/助手入口保留当前服务路径。

`pkg/api/http/controller/main.py` 构建 Quart 应用、注册路由组、提供构建好的 SPA，并用 MCP 分发器包装 ASGI 应用。

- HTTP 路由组位于 `pkg/api/http/controller/groups/`。
- 服务层逻辑位于 `pkg/api/http/service/`。
- 构建好的 Web UI 从前端构建路径提供服务，并采用 SPA 回退。
- MCP 服务位于 `pkg/api/mcp/`，挂载于 `/mcp`。
- MCP 挂载仅绑定已认证的请求身份。每个工具在会话管理器的执行任务内，在语言查询或服务访问之前，打开自己的工作区持久化范围；数据库范围不得从 ASGI 分发器继承。

MCP 服务特意只公开 API 的精选子集。工具直接调用服务类，而非通过 HTTP 请求回到 LangBot。

维护规则：新增、移除或变更应向智能体开放的 HTTP 端点时，同步更新相应 MCP 工具及 `skills/` 下有关的仓库内技能。

<a id="persistence-and-configuration"></a>

## 持久化与配置

持久化以 `pkg/persistence/mgr.py` 为中心。

- SQLite 是默认数据库；支持 PostgreSQL。
- 每个 SQLite 连接为写入并发突发设置 30 秒的 `busy_timeout` 及 64 MiB 的 `journal_size_limit`，包括迁移或连接池销毁后重建的连接。SQLite 默认自动检查点策略及同步设置保持不变。限制减少 WAL 重置时保留的空间；不限制活跃事务或读取者锁定的 WAL。在线维护不定期强制检查点，也不截断 WAL 文件。诊断持续过度增长应检查检查点进度及实际事务生命周期，再缩短负责的事务，而非强迫读取者结束。
- 在模式初始化及迁移之后，每次 SQLite 启动都在运行时设置及生产者启动之前完成 `wal_checkpoint(TRUNCATE)`。锁等待允许最长 60 秒；检查点 I/O 可更长。检查点未完成会使启动失败，但不会撤销成功迁移，下一次启动即使已经在模式 head 也会重试。随后恢复连接 busy timeout。PostgreSQL 不受影响。
- SQLite 文件使用增量 auto-vacuum。迁移 `0042_sqlite_incremental_vacuum` 在生产者启动前转换现有文件；需要完整重建时，具有已验证备份，并在转换失败时恢复。新文件在创建表前启用格式。监控清理以独立、自适应批次回收空闲页（1–512 页，从 8 页开始，目标 25 ms），批次间暂停 250 ms，每轮预算为两秒，预算耗尽后不开始新批次。忙碌的写入者优先。在线清理期间不运行完整 `VACUUM` 或强制 WAL 检查点。
- 模型位于 `pkg/entity/persistence/`。
- `pkg/persistence/media.py::MediaReferenceText` 在 ORM/Core 写入时验证已绑定对话载荷，同时保留现有 TEXT 模式和字符串 API。它拒绝可识别的结构化内联图片：需保留的图片在序列化前通过 `MediaCache.externalize_chain_dump()` 处理，而仅含元数据的快照及转录使用 `redact_inline_images()`。读取及比较保留历史值以供增量清理。运行时/适配器消息、任意诊断文本及不透明字符串不属于该契约。
- `pkg/persistence/resource_urls.py` 在带类型的 SQL 边界于源事务中对保留消息、历史及监控里的结构化资源 URL 字段进行驻留。`MediaReferenceJSON` 保留原生 JSON 监控详情。载荷保存指向全局 `resource_urls` 目录的不透明引用；带类型的 SQL 读取及比较将其展开为当前 URL，保留 API 形状及源记录授权。配置 URL 及自由文本中的 URL 不在此范围。目录查询仅使用主键及 URL 哈希唯一索引。成功刷新覆盖当前 URL 并持久化检查时间，即使标准 `get_msg` 返回相同 URL。收敛的 URL 仅保留 ID 重定向，不保留旧 URL。PostgreSQL 行锁串行化并发刷新。SQLite 按引擎串行化刷新，在上游调用期间不持有写事务，随后在短暂的 immediate 写事务中检查目录快照，避免覆盖另一引擎的新结果。有界内存别名使复用的 Runner 载荷可解析旧 URL，而不在数据库保留这些 URL。迁移 `0041_resource_urls` 在生产者启动前用源创建时间戳规范化现有载荷；降级在删除目录前展开引用。
- 两种后端的不带时区 SQL `DateTime` 列保存 UTC-naive 值。在绑定边界使用 `pkg/persistence/datetime_utils.py::as_naive_utc` 规范化带时区的值，包括截止时间、租约、事件时间及查询/保留界限；不得仅去除偏移量。现有 naive 行代表 UTC。进行应用比较及 epoch 序列化时恢复 UTC 时区感知。Runner 账本/事件/转录存储遵循现有模式契约，无数据迁移，亦不改变日志/租户授权。
- 新模式从当前元数据创建，再运行 Alembic 迁移至 head。LangBot 4.x 不升级 3.x 数据库。
- 新模式变更使用 `pkg/persistence/alembic/versions/` 下的 Alembic；4.x 没有旧版迁移链。

配置从 `src/langbot/templates/config.yaml` 开始，首次运行生成至 `data/config.yaml`。新文件选择数据库技能/内容持久化与网络 Box 传输；旧版显式选择及缺失键的旧行为保持兼容。生产者启动前，按数据库拥有的进度及隔离控制导入有范围的旧版发布及本地资产，保留旧来源；参见[技能持久化](dev-docs/SKILL_PERSISTENCE.md)。大多数长期存活的管理器从 `ap.instance_config.data` 读取配置。

存储维护对 CAS 文件及历史内联图片都应用 `storage.media_cache.retention_days`。内联图片过期使用所属记录的创建时间，并保留文本、URL 及记录身份。不回填 CAS。`pkg/storage/inline_media_cleanup.py` 每次处理一行载荷，每次维护每表最多 100 个以索引选择的候选或 8 MiB JSON 字符（超大单行可超过后一限制）。运行事件没有工作区列，因此其候选游标也会越过其他工作区或缺失的记录；仅在检查工作区归属之后加载载荷。持久工作区元数据游标及时间戳/身份索引使已处理历史不再进入后续扫描；新写历史须保留实际创建时间戳。更新与游标推进一同提交。无效的历史 JSON 保留。载荷移除后 SQLite 页可供复用；此任务不自动 vacuum 数据库文件。

<a id="conversation-summary-boundary"></a>

### 会话摘要边界

`MonitoringService` 将所有交互式会话列表委托给 `pkg/persistence/` 中的 `SessionSummaryReader`。读取器从 `monitoring_sessions` 选择公开列，不联接历史也不修复，使列表成本与历史载荷大小无关。会话描述对话，而非执行；API 筛选语义见 [LangBot MCP 操作](skills/skills/langbot-mcp-ops/SKILL.md#unified-execution-monitoring)。

`SessionSummaryWriter` 在源写入的工作区事务中更新摘要。每条不同的消息记录仅计数一次，包括助手及失败记录。平台 `message.received` 事件仅在没有非助手消息与其事件 ID 或旧版消息 ID 匹配时贡献计数。重放不增加计数；迟到关联仅一次消除入口计数，包括跨群组/话题会话。观察到的起始/活动时间戳永不缩小会话时间范围。实时写入及离线初始化共用源映射。

所有显示字段来自一个源快照，包括空值。缺失名称显示用户 ID，而非继承另一记录的名称。非助手来源优先于助手来源，其后以时间戳及二进制源键排序。处理器筛选匹配选定快照。不可变消息胜者折叠进 `base_snapshot`；尚未覆盖的入口在其收据上保留可替换的 `candidate_snapshot`。覆盖或转移入口会以原子方式恢复剩余胜者，无需读取历史。

收据及事件锚点限定在工作区范围内，在历史保留策略下按有界批次过期。过期保留计数器，并在同一事务中把未覆盖入口快照封存进基底。摘要仅在其收据全部消失后删除。此保留窗口内保证去重及迟到关联。

迁移 `0040_session_summaries` 将历史工作区标记为待处理。OSS 启动时在开始 HTTP 或消息生产者之前自动完成 `SessionSummaryBackfill`，随后在同一进程内继续；不需要手动回填或额外容器重启。批次及进度一同提交，中断启动从游标恢复。初始化范围有界，永不选择消息正文或变量；源历史已过期时保留历史计数作为下限。无效或过大的必需元数据会停止启动以便诊断。新数据库及已完成初始化跳过历史扫描；待处理的源写入仍被阻止。没有请求时修复或后台修复。

Cloud 运行时保留初始化门槛，因为其他实例可能并发写入。对于 Cloud 部署或手动维护，停止**全部**写入者、备份数据库、应用迁移，并在开始服务前对每个待处理工作区运行下列命令。将指定环境变量设为 `sqlite+aiosqlite` 或 `postgresql+asyncpg` 数据库 URL；SQLite 必须指向现有文件。连接必须有权访问已迁移模式及工作区。

```bash
uv run python -m langbot.pkg.persistence.session_summary_backfill \
  --workspace WORKSPACE_UUID --writers-stopped \
  --database-url-env LANGBOT_SUMMARY_DATABASE_URL
```

## 前端

前端位于 `web/`，是使用 React Router 7、shadcn/ui、Tailwind CSS 及 pnpm 的 Vite SPA。尽管部分历史文件名如此，它并非 Next.js。

开发中，`pnpm dev` 在 `:3000` 提供 UI，并读取 `VITE_API_BASE_URL` 以调用 `:5300` 的后端。生产中，构建好的前端打包进 Python 发行包，由后端提供服务。

保持前端 API 行为与 `pkg/api/http/service/` 和路由组一致。面向用户的字符串必须使用现有 i18n 设置。

## 面向智能体的接口

LangBot 特意设计为对智能体友好。面向智能体的接口是架构组成部分，并非附加文档。

- `skills/` 是仓库内技能的唯一事实来源。
- `pkg/api/mcp/server.py` 在 `/mcp` 公开 LangBot MCP 服务。
- `lbctl` 从终端调用经认证的 HTTP Service API；其源码及发布版本位于 `langbot-cli`。
- `api.global_api_key` 无需浏览器登录即可认证 API/MCP 访问。
- `AGENTS.md` 和 `ARCHITECTURE.md` 告诉编码智能体仓库如何工作。

其中任何一项发生改变且行为或契约有变时，更新其他相关项。API、MCP 工具及技能是一个系统；不同步是缺陷。

## 到哪里修改

- 新 HTTP API：在 `pkg/api/http/service/` 增加或调整服务，在 `pkg/api/http/controller/groups/` 调整路由组，添加测试；如果面向智能体，更新 MCP/技能。
- 新平台适配器：添加 `pkg/platform/sources/*` 适配器、按需要添加组件元数据/模板、i18n、文档及测试/冒烟覆盖。
- 新流水线行为：在 `pkg/pipeline/` 下添加或扩展流水线阶段族；避免将流水线规则放到适配器中。
- 新 LLM 供应商/请求器：在 `pkg/provider/modelmgr/` 及相关服务/UI 接口中工作。
- 新 LLM 工具来源：有目的地扩展 `pkg/provider/tools/loaders/` 和 `ToolManager`。
- 新插件组件/API/协议：在与 LangBot 桥接代码相同 PR 中修改 `sdk/`；在发布依赖它的独立 Core PyPI 包前先发布 SDK。
- 新 Box 能力：同时修改 `pkg/box/` 及 `sdk/src/langbot_plugin/box/`，以及配置与测试。
- 新数据库模式：添加 Alembic 迁移。

## 设计取向

- 保持平台转换、流水线编排、供应商执行及运行时协议分离。
- 复用现有注册表与服务层，而非添加平行路径。
- 优先采用小而明确的智能体接口，而非公开所有内部 API。
- 将与 SDK 的跨仓库契约当作公开接口。
- 首先在最小实用层测试行为，然后为运行时或平台变化补充集成/端到端覆盖。

## 文档仓库

公开文档站位于 `docs/`，使用 Node.js 24 及 Fumapress 构建。内部设计及评审笔记位于 `dev-docs/`。落地站点保留其 `docs` 子模块路径，但跟踪 LangBot `master`，从嵌套的 `docs/` 目录构建。旧 `langbot-app/langbot-docs` 仓库可以归档；发布从不写入其中。发布与切换详情参见 `dev-docs/DOCS_MIGRATION.md`。
