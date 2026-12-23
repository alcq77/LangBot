# Application API 基础

application 包在 Core 内提供可调用的业务边界。
使用方提供可信身份和操作参数，随后收到已验证的结果或稳定的应用错误。
HTTP、MCP、管理助手和 `lbctl` 通过协议适配器共享这一边界。

## Workspace 助手

助手通过三个工具访问 Workspace 操作；其构建工作流和读取网页的方式见
`dev-docs/architecture/workflow-system.md`。`workspace_search` 和 `workspace_describe`
发现调用者获授权的操作。`workspace_call` 在用户批准任何写操作后，通过
ApplicationAPI 调用这些操作。`present_setup_plan` 收集选择。
助手在批准时再次验证已保存的批次。

两个仅账号可用的操作支持此流程。`monitoring.operation_logs`
要求 `audit.view` 并返回过滤后的审计摘要，含有界变更及完整性判定。
`pipeline.configure_local_agent` 要求 `resource.manage`，设置流水线的 LocalAgent
模型、提示词、知识库及插件绑定。两者均使用助手暴露级别。

## HTTP 操作传输

`OperationsRouterGroup` 暴露采用 `USER_TOKEN_OR_API_KEY`
认证的 `/api/v1/operations`。只有目录 GET 使用 `operation_catalog()`。
单个操作的 GET 使用 `lookup_operation()` 并构建选中操作的 schema。
两者均应用主体和权限过滤，并省略 `exposure: none`。
POST 查找请求的 ID，无需生成目录 schema。它们可以调用已知 ID，包括未在发现列表中展示的流式操作。
`execute()` 和 `stream()` 强制实施现有主体、权限、输入、部署位置和审计规则。
传输层不重复实现操作处理器。

POST 输入为 JSON 对象；空请求体表示 `{}`。忽略顶层
`workspace` 和 `workspace_uuid` 选择器；只有经过认证的 `RequestContext`
选择 Workspace。Multipart/二进制输入保留专用 HTTP 路由。
应用错误保留状态、代码、消息与详情。流将每个已验证结果序列化为 SSE data 帧，
成功时以 `done` 结束，失败时以带 `{code,msg}` 的 `error` 结束，
断连时关闭应用迭代器。错误的执行模式在开始流式输出之前返回 HTTP 400。

本地 Chroma 和 SeekDB embedding 使用已验证模型的 Workspace 进行准入。
两个请求器均传播 `BlockingWorkCapacityError`，从而允许应用错误映射器返回
HTTP 429（`blocking_work_capacity_exceeded`）。
取消调用者会记录一次 embedding 错误并立即传播取消。
worker 跳过已取消的排队调用，并完成正在运行的推理。
worker 排空每个条目时释放容量。

`operation.binary_base64` 能力声明递归二进制输出编码：
HTTP 结果及 SSE 事件将 `bytes` 和 `bytearray` 编码为带填充的标准
RFC 4648 base64，而非 URL 安全 base64。传输描述使用
`contentEncoding: base64` 标记二进制输出字段。应用处理器及内部 Python 使用方保留原始二进制值。

API 密钥可以在相同 `resource.manage` 及逐授权权限上限下确认插件授权。
API 密钥确认时重新验证每项请求的授权，包括保留的授权；兼容性确认仍要求整个旧版声明。
这不允许 API 密钥授予处理器操作权限。
应用审计记录保留确认者的 `api_key_uuid`。

有关请求、响应格式、SSE 处理及能力协商，见
`docs/en/tags/readme.mdx` 的公开 Service API 概述。

<a id="where-to-put-operation-policy"></a>

## 操作策略的放置位置

新增操作时从注册入手。派发器负责执行顺序、租户作用域、授权及审计完成。
使用操作 ID 进行查找及追踪标识。
依赖特定操作的决策不要放入派发循环。

* 对多个操作共用的策略使用注册元数据。
  Workspace 操作默认使用框架审计。仅在处理器负责决定是否记录成功变更时，
  设置 `success_audit='handler'`。例如保存未变更的治理设置不会产生变更事件。
  拒绝、失败及取消仍经过框架。
* 不同的负载形状使用专用输入契约或结果适配器。
  例如 Pipeline 写适配器报告忽略的配置键。
  暴露 `include_secret` 的服务必须声明其所需权限。
* 将调用授权保留在可信 Host 代码中。
  `authorization_order` 决定多项检查均失败时报告哪项拒绝。
  持久运行恢复需要显式选择加入，并进行相同 Workspace 及安装检查。
  这些选择不进入传输 schema。
* 启动时连接各层之间的依赖。Box 执行器接收投递接口，由 Core 提供平台实现。
  动态导入或通过 `ap` 查找仍构成依赖。

lint 任务检查共享派发器中的字面动态导入和直接按操作名称分支。
它不能推断所有运行时依赖。审查注册变更，并测试预期行为及保留默认行为的对照操作。
审计变更还需通过 HTTP 使用 `p0_permissions` 套件检查持久化记录。

## Workspace 操作

`workspace.sandbox.update`、`.check` 和 `.test` 操作通过 HTTP 和 MCP 接收可选 `e2b_source`。
对于托管沙箱，使用无草稿的 `platform`；对于自带凭据，使用带草稿或已保存 BYO 凭据的 `workspace`。
选择 platform 会保留已保存的 Workspace 凭据。两项 platform 检查均为只读。
只有 Workspace 连接测试可创建临时沙箱。
设置响应在 `platform_sandbox` 中暴露价格和可用性，而不返回平台端点或密钥。

Workspace 沙箱重置为 `workspace.sandbox.reset`，拥有 `workspace.update` 的成员、API 密钥及支持管理员
可通过 `DELETE /api/v1/workspaces/current/sandbox` 使用。
它原子化移除此 Workspace 的后端、凭据来源、私有 E2B 配置及限制覆盖。
支持重复重置。进行中的任务保留其快照。
该操作为 `exposure='none'`，因此 MCP、Workspace 助手及插件工具不会获得它。
SDK proxy 目录不变。`lbctl` 独立回读要求 `workspace.view`。

CLI 能力响应也声明现有 `plugin.permissions.get` 操作。
权限审批继续使用现有仅账号确认路径。
`lbctl` 读取请求/有效权限，并引导用户至所选 Workspace 的 WebUI 扩展页面。

`ap.application_api.operation_catalog()` 返回显式操作白名单，
含版本、权限、主体约束、副作用、执行模式及输入和结果的 JSON schema。
目录覆盖现有 Workspace 管理能力：

| 领域 | 能力 |
| --- | --- |
| 流水线及 Agent | CRUD、元数据、扩展配置、迁移预览/执行、诊断运行、运行历史及事件 |
| 工作流 | CRUD、复制、选项、测试运行、运行历史、版本历史及恢复、Workspace 数据表和行（`workflow.*`） |
| 定时任务 | CRUD、预览、暂停/恢复/归档、触发、运行及取消、聊天提醒（`schedule.*`） |
| 模型及服务商 | LLM/embedding/rerank CRUD 及测试、默认值、发现、服务商凭据授权 |
| 机器人及平台 | CRUD、路由与试运行、消息、管理员、适配器元数据及凭据设置会话 |
| 知识 | 知识库、摄取任务、文件、检索、引擎 schema 及解析器发现 |
| 扩展 | 插件市场搜索、安装/配置/资产/日志、MCP 服务/资源、技能及文件、工具 |
| Workspace | 当前 Workspace、语言、成员资格、邀请、API 密钥及 Webhook |
| 运维 | 监控及导出、治理及审计、任务状态、Box 可见性、设置向导及存储统计 |
| 对话 | 管理助手对话/运行及 Pipeline 聊天历史、重置、连接与广播 |

服务支持的操作复用现有业务签名构建严格的 Pydantic 输入。
仅暴露 `service_operations.py` 中明确列出的方法；新增公开服务方法不会自动发布操作。
领域配置对象仍为字典，因为其 schema 归服务商、插件或现有资源服务所有。
这些服务保留验证、配额、秘密占位符恢复及运行时副作用。

```python
# context is established by a trusted authenticator, never from request JSON.
result = await ap.application_api.execute(
    'pipeline.get', context, {'pipeline_uuid': pipeline_uuid}
)

async for frame in ap.application_api.stream(
    'agent.debug.stream', context,
    {'agent_uuid': agent_uuid, 'payload': {'text': 'hello'}},
):
    consume(frame)
```

Workspace 仅来自 `RequestContext`。每次调用检查操作权限和当前执行绑定/代次，
然后在业务调用中传递该租户及其消息语言。
业务服务需要时仍保留额外身份约束：成员资格、交互式服务商授权、助手对话及
Pipeline 迁移需要账号。API 密钥授权不会被其创建者的角色替代。
可信调用者必须在构建上下文之前解析认证、密钥撤销/过期及当前账号成员资格。

秘密读取要求相应秘密管理权限。
变更操作保留领域现有授权与资源所有权检查。
审计记录使用现有 Workspace 配置及有界写入器，并记录操作身份和结果；
原始参数不复制到通用追踪中。
排队任务保留其 Workspace/代次，并在访问插件之前重新验证运行时准入。

`ApplicationAPIException.error` 携带 `code`、`message`、`status_code` 及
可选结构化 `details`。协议适配器将该对象映射至其自身响应形式。
无效输入和输出显式失败。取消不会转换为成功，写操作从不自动重试。
Pipeline 运行超时保留现有 `unknown` 结果：超时不证明执行失败或已回滚。

修订 `0071_operation_log_unknown` 允许审计表接受该结果。
启动更新后的 Runtime 之前运行 Cloud 发布迁移。
SQLite 升级重建日志表，因此须为副本留出空间。
降级到 `0070` 要求不存在 `unknown` 行。
修改已存储结果会使其审计哈希失效。
迁移无法恢复较早丢弃的事件。

流式作用域位于带有界队列的隔离生产者任务中。
关闭 Agent 调试流会取消其执行。
管理助手流保留现有分离运行行为；使用显式停止操作取消助手运行。
使用方应通过 `contextlib.aclosing` 关闭仅部分消费的迭代器。

## 执行上下文操作

`ExecutionAPI` 发布已安装插件或运行中的处理器可使用的现有 Core 业务动作。
目录描述每个动作的输入/输出 schema、流式模式及所需插件/运行作用域。
涵盖模型和 RAG 访问、工具、事件回复及平台动作、状态/历史、运行控制及交互、Box/文件操作。

```python
from langbot.pkg.api.application.execution import ExecutionAPI, ExecutionAPIContext

api = ExecutionAPI(ap)
catalog = api.catalog()
context = ExecutionAPIContext(binding=trusted_installation_binding, run_id=run_id)
result = await api.invoke(operation_id, context, arguments)
```

调用者必须提供 Core 建立的可信安装绑定。
基础层调用现有受保护的动作派发器，保留安装修订/授权检查、活动部署位置及冻结的运行资源。
绑定运行的上下文还验证该运行属于此安装的 Workspace 和插件。
参数不能覆盖运行 ID，也不能通过省略它回退到旧版插件路径。
仅插件操作保持显式，不能用绑定运行的上下文调用。
流隔离也防止一个使用方的上下文泄漏到另一使用方的任务。

当部署位置及授权检查可共享短租户事务时，`ExecutionOperation` 可选择启用 `shared_admission=True`。
事务在处理器运行之前关闭。
绑定运行的调用和带审计关联的调用保留单独检查。
如果调用者已经拥有租户事务，准入使用现有 session，不嵌套工作单元。
调用者处理过的权限拒绝不得强制回滚无关写入。
此内部设置不进入公开目录。

### LangRAG 存储

Core 在知识库初始化时确定存储路径，包括草稿的第二次保存。
仅无 embedding 模型的 LangRAG 使用 `full_text`。
现有 `vector_upsert` 动作对该路径接受显式空向量，并要求每块的文本和处理文件 ID。
搜索及列表仅暴露当前 Workspace 和知识库中已完成的文件。
SDK 为文本查询发送空查询向量。现有 `knowledge.vector` 授权仍适用。
带 embedding 模型的新 LangRAG 知识库使用 `vector` 存储，并保留其配置的检索设置。
升级前的知识库及其他引擎保留 `legacy` 存储路径。

### 编辑 LangRAG 文档

Workspace 助手及 MCP 使用目录操作列出文件、读取当前或历史修订、创建文档及替换唯一段落。
助手对写操作请求审批。账号及 API 密钥客户端可以直接使用操作端点，包括完整保存及版本恢复。
`knowledge.document.edit` 要求精确旧文本及预期版本。读取和最终发布均检查版本。

聊天 Agent 仅在收到入站平台消息时获得 Host 工具 `knowledge_document`。
其所有者从活动 Runner 的 `knowledge-bases` 中选择 `config.editable_knowledge_base_uuids`。
Host 取此列表与解析后资源的交集，并检查 Runner 工具权限及安装的 `knowledge.read` 授权。
该工具使用现有 Runner 工具协议。运行快照及当前 Agent 配置必须同时授权目标。
工具调用构建限定至 `knowledge.file.list`、`knowledge.document.get`、`knowledge.document.create`
及 `knowledge.document.edit` 其中一项的处理器上下文。
工具不能发布完整替换、恢复版本、删除文件或修改索引设置。
现有独立授权的 Workspace 操作保留自身作用域。

### 工作流运行

运行中的工作流是安装及运行之外的第三类可信调用者：`WorkflowExecutionContext`，
由 Core 根据存储定义构建。`ExecutionAPI.workflow_catalog()` 列出其操作。
共享 ID 运行与插件动作相同的代码（`capabilities.py`）；
作用域为 `workflow` 的操作不出现在 `catalog()` 中，因此 SDK 契约不变。
存储所有者 `workspace` 为插件的 Workspace 存储；`workflow` 为单个定义的私有存储。
状态操作读写工作流记忆。`call_application_operation` 限制为已保存 graph 中的操作。

## 范围与采用

该基础层覆盖显式目录中列出的 Workspace 和执行业务能力。
将插件发布至 Space 及 Git 同步保留在现有 HTTP 路由中。
实例管理、账号登录/引导、公开入站、OAuth 回调、传输资产及内部 Runtime 握手/chunk/ping 消息
保留在各自所属边界。复合 HTTP 响应布局（例如组合监控页面）是使用方对这些操作的投影。
这不增加新平台 API 或新实例级权限。

现有路由不调用新的应用派发器。
该基础层不修改任何 SDK 协议或 `lbctl` 命令。

使用方采用时，应通过每种所选传输验证相同操作，包括访问拒绝、资源缺失、输入无效、
取消及秘密处理。现有 Core 冒烟测试实际执行当前使用方；
它本身不足以证明新使用方集成。

## Agent 发起的插件安装

向插件及处理器暴露 `plugin.marketplace.search`、`plugin.install.marketplace`
和 `task.get`（`exposure='all'`）。安装属于 `dangerous`，
因此处理器工具选择器显示敏感工具警告，并且它从不属于默认工具集。
`plugin.*` 和 `plugin.install.*` 仍是无效通配符，因为 GitHub 及本地安装仍为仅助手可用或不暴露。

对于 `PLUGIN` 和 `PROCESSOR` 主体，`install_marketplace` 额外拒绝
`auto_confirm_permissions`，拒绝 Workspace 中已经存在安装的目标（升级及重装仍由成员执行），
并遵守 `plugin.enable_marketplace`。
新安装以禁用状态持久化，直到成员确认其权限。
`task.get` 向账号、支持管理员及 Core 之外的所有主体返回稳定公开投影，
包括 `pending_permission_confirmation`。

## 插件及 Agent 的 Workspace 语言

`workspace.language.get` 向插件及处理器暴露（`exposure='all'`、风险 `read`、权限
`workspace.view`）。返回 Workspace 的 `message_language`（Core 用于后端消息及默认回复的值，默认
`en_US`）以及 `supported_languages`，以便插件及 Agent 工具本地化自身输出。
它从可信上下文读取 Workspace，不接受参数。`workspace.language.update` 仍仅限成员/API 密钥，
因此 `workspace.language.*` 和 `workspace.*` 仍为无效通配符。
LocalAgent 声明该操作；SDK 将其暴露为 `workspace.workspace.language.get()`。
HTTP（`GET /api/v1/workspaces/current/language`）及 MCP
`get_workspace_message_language` 工具不变。
