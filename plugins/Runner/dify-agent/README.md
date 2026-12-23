# Dify Agent

`remove-think`（布尔值，默认 `false`）隐藏带 think 标签的推理内容，包括尚未结束的推理。`app-type` 也接受 `chatflow`。

`show-citations`（布尔值，默认 `false`）在最终回复后附上 Dify 引用的知识文档（“引用和归属”/知识检索结果），按文档去重，最多 5 篇；`citations-title` 设置标题（默认 `引用：`）。Dify 仅返回文档名称，不返回下载链接。

将 Dify 应用作为 LangBot Runner 运行。

## 文件

对于聊天或 Agent 应用，属于助手的 Dify 文件事件可以向原始 LangBot 对话返回文档或图片。工作流结束输出也可包含带类型的 Dify 文件对象。Runner 使用受支持的 Core/SDK 运行输出能力，在服务成功结束后注册文件。聊天链接或输入文件并不是发送文件的请求。配置的 Dify 端点必须在同源地址提供签名后的 `/files/tools/<id>.<ext>` 或 `/files/<id>/file-preview` / `image-preview` URL。下载文件时不携带 Dify API 密钥，也不跟随重定向。设置 `output-files-enabled=false` 可禁用文件投递。默认 `response-mode=streaming` 保留原有 SSE 行为；对于返回最终 JSON（包括输出文件记录）的 Dify 应用，选择 `blocking`。如果阻塞式聊天返回消息 ID 而无文件记录，Runner 会检查同一用户、同一对话中最近 20 条消息，寻找完全匹配的 ID。

## Runner ID

`plugin:langbot-team/DifyAgent/default`

## 配置（静态）

配置是**静态的**，不应包含运行时状态。仅支持以下静态字段：

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| base-url | string | 是 | https://api.dify.ai/v1 | Dify API 基础 URL |
| advanced-settings | boolean | 否 | false | 显示提示词与超时调整控件 |
| api-key | secret | 是 | '' | Dify Service API 密钥 |
| app-type | select | 是 | chat | 应用类型（chat/chatflow/agent/workflow） |
| base-prompt | text | 是 | 文件处理指令 | LangBot 输入为空时使用的备用指令 |
| timeout | integer | 否 | 30 | 请求超时（秒） |
| stream-budget-mb | integer | 否 | 16 | 单次流式响应的字节预算（MiB）；单个事件可使用其 1/16（至少 1 MiB） |
| langbot-assets-enabled | boolean | 否 | false | 每次运行注册短期 LangBot 资产令牌，并传给 Dify 输入 |
| langbot-assets-gateway-host | string | 否 | 0.0.0.0 | 本地 LangBot Asset Gateway 的主机地址 |
| langbot-assets-gateway-port | integer | 否 | 8765 | 本地 LangBot Asset Gateway 的端口 |
| langbot-assets-gateway-request-timeout | integer | 否 | 60 | 单次网关工具调用超时 |
| langbot-assets-token-ttl | integer | 否 | 3600 | 每次运行令牌的有效期（秒） |
| langbot-assets-input-name | string | 否 | langbot_asset_run_token | 接收运行令牌的 Dify 输入变量 |

**注意：** 不要将 `conversation_id` 放入配置。使用 `RunnerContext.state` 管理对话状态。

## 能力

- `streaming`：支持
- `multimodal_input`：支持
- `interactions`：支持

## Dify 1.18 Agent 应用

使用 Dify Agent Runner，设置 `app-type: agent`，并提供已发布应用的
Service API URL 和密钥。LocalAgent 是独立的、由模型支持的 Runner；
Dify 应用的 Service API 并不是 OpenAI 兼容的模型端点。

Dify 新版 Agent 应用以 `agent_message` 发出过程文本，以 `message` 发出最终答案。
Runner 将二者视为不同的流：一旦收到 `message`，其答案将替换过程文本预览，而非追加。
仅发出 `agent_message` 的旧 Agent 仍可正常工作。
同一流中的重复分块不会因内容相同而被删除。

旧 Agent 的空 `agent_thought` 事件不会刷新答案缓冲区；
`message_end` 仍结束响应。对于工作流，最终 `summary` 输出
或显式 Answer 节点输出优先于缓冲的 `text_chunk` 事件；
仅在未生成显式答案时才使用后者。

## 工作流人工输入

当 Dify 发出原因是 `human_input_required` 的 `workflow_paused`，或直接发出
`human_input_required` 事件时，Runner 请求 LangBot 投递结构化交互，并在同一次运行内等待验证后的提交。
随后通过 `/form/human_input/{form_token}` 恢复 Dify。其响应本身可能流式发出事件；否则 Runner 读取 `/workflow/{workflow_run_id}/events`。
工作流再次暂停时将创建新的交互，可再次恢复。
表单作为原子步骤发出：Runner 每次收集一个字段，然后发出操作按钮。
这适配了仅支持单选或仅操作确认的 LangBot 投递适配器。

服务商续接数据不包含在交互负载中。
Runner 仅在活动运行中保留 `form_token`、`workflow_run_id`、Dify 用户标签及字段/操作映射；
这些信息不会被持久化，因此过期或中断的交互必须重新开始。

选定的 Runner 绑定必须允许交互，投递适配器必须支持所请求的字段/操作形式。
仅支持部分交互的适配器改为投递请求的纯文本备用内容。
目前官方适配器提供按钮和单选回调；
自由文本和文件表单字段需要未来的适配器能力支持，才能通过这些界面恢复。

## 运行时状态

通过 `RunnerContext.state` 和 `RunnerResult.state_updated` 管理对话状态：

### 读取状态

Dify 将每个对话绑定到创建该对话的终端用户（`user`）。共享上下文的群组使用群组作为服务商用户（见 `user-id-source`），
但单个 LangBot 对话仍可能承载多个服务商用户（例如没有 Host 会话 ID 的运行，或较旧插件版本写入的状态）。
因此 Runner 在 `external.conversation_ids` 下为每个服务商用户保留一个 Dify 对话 ID（以用户哈希为键，限制为最近的 256 个用户）：

```python
conversation_id = ctx.state.conversation.get("external.conversation_ids", {}).get(owner_hash)
```

优先级：
1. `external.conversation_ids[owner_hash]`（当其为 Dify UUID 时）
2. `external.conversation_id`（旧版，最后一次对话），仅在每用户映射尚不存在时使用
3. 空字符串（开启新的 Dify 对话）

如果 Dify 针对已存储的 ID 返回 `404 Conversation Not Exists`（已删除或属于其他用户），Runner 使用新对话重试一次。

刻意不将 Host 提供的 LangBot 对话 ID 发送给 Dify，
因为 Dify 拒绝非 UUID 的 `conversation_id` 值。

### 更新状态

Runner 为 `external.conversation_ids` 和旧版 `external.conversation_id` 输出 `state.updated`，
二者均使用 `scope="conversation"`。

LangBot host 持久化此状态，并在下次运行时加载。

## 通过 Dify MCP 回调 LangBot 资产

当 Dify 应用针对网关 URL 注册了 MCP 服务商时，
Dify 可通过 SDK Asset Gateway 回调 LangBot 资产。

### 前置条件

- Dify 应用必须是已启用 MCP 工具的 Agent 应用。
- LangBot Runner 必须通过此插件安装，并由流水线选择为
  `plugin:langbot-team/DifyAgent/default`。
- SDK Asset Gateway 必须可由 Dify 访问。对于 Dify Cloud，这意味着需要公共 HTTPS URL，
  转发至网关的 `/mcp` 端点。临时隧道可用于测试，但生产环境应使用稳定的域名或反向代理。
- Dify 应用需要 Service API 密钥，以便 LangBot 调用 `https://api.dify.ai/v1`。

对于 Dify Cloud，MCP 服务商 URL 应类似：

```text
https://example.com/mcp
```

### 配置 Dify Cloud

1. 打开 Dify Cloud，进入 **Tools -> MCP（工具 -> MCP）**。
2. 为 LangBot Asset Gateway 创建 MCP 服务商。
3. 将服务商 URL 设为公共网关 URL，例如
   `https://example.com/mcp`。
4. 确认 Dify 可以发现 LangBot 工具。预期工具集为：
   `langbot_list_assets`、`langbot_get_current_event`、
   `langbot_history_page`、`langbot_retrieve_knowledge`、
   `langbot_get_tool_detail` 和 `langbot_call_tool`。
5. 打开目标 Dify Agent 应用配置，附加 LangBot MCP 工具。
6. 添加与 `langbot-assets-input-name` 匹配的隐藏文本输入变量，默认名称为：

```text
langbot_asset_run_token
```

7. 添加提示词指导，要求应用在每次 LangBot MCP 工具调用时将该输入值作为
   `run_token` 参数传入。最小提示词模板如下：

```text
For every LangBot MCP tool call, set run_token exactly to:
{{langbot_asset_run_token}}
Call langbot_list_assets first when you need to discover available LangBot
assets for the current run.
```

8. 使用兼容工具调用的聊天模型。例如，`gpt-4o-mini` 可用于此流程。
   避免拒绝 Dify 工具结果消息格式的模型；已观察到 `o3-mini` 出现如下错误：

```text
Unsupported value: 'messages[3].role' does not support 'function' with this model.
```

### 配置 LangBot

在 LangBot 流水线中选择 Dify Runner 并设置：

```text
base-url = https://api.dify.ai/v1
api-key = <Dify app Service API key>
app-type = agent
timeout = 120
langbot-assets-enabled = true
langbot-assets-gateway-host = 0.0.0.0
langbot-assets-gateway-port = 8765
langbot-assets-gateway-request-timeout = 60
langbot-assets-token-ttl = 3600
langbot-assets-input-name = langbot_asset_run_token
```

Runner 在调用 Dify 前注册运行作用域的令牌，并在运行结束时删除。
网关拒绝没有有效令牌的工具调用。

公共 Dify MCP 服务商 URL 必须路由到同一网关实例。
Runner 只将短期令牌注入 Dify 输入，不会创建或更新 Dify MCP 服务商。

### 验证流程

使用 LangBot Debug Chat 或其他真实 LangBot 运行。
不要仅依赖 Dify Cloud 预览，因为预览不会自动接收有效的
`langbot_asset_run_token`。

发送类似如下的提示词：

```text
Call LangBot MCP tool langbot_list_assets first, using the injected run_token.
If the tool call succeeds, reply only LANGBOT_DIFY_MCP_OK.
If the token is missing or invalid, reply RUN_TOKEN_FAILED.
```

通过的运行应在 LangBot 中显示哨兵响应，并在后端日志中显示类似以下的记录：

```text
assistant: requested tools: langbot_list_assets
```

### 限制

- Dify Cloud 无法访问 `localhost` 或私有局域网网关。MCP 服务商 URL 使用公共 HTTPS。
- 临时隧道 URL（例如 `trycloudflare.com`）仅适合测试。隧道停止或变化时，Dify MCP 服务商 URL 将失效。
- 运行令牌短期有效且限定于一次运行。仅在 LangBot 通过此 Runner 调用 Dify 时注入，运行结束时停用。
- Dify Cloud 预览调用通常无法使用 LangBot MCP 工具，除非手动提供来自真实 LangBot 运行的有效令牌。
- Dify 应用提示词必须始终向每次 LangBot MCP 工具调用传入 `run_token`。网关拒绝缺失或无效的令牌。
- 模型兼容性很重要。Dify Agent 模型必须支持 Dify 工具执行器生成的 function 或 tool 消息角色。
- 网关仅暴露当前 LangBot 运行允许访问的资产：当前事件、历史分页、知识检索、工具详情及工具调用。
- 网关生命周期与 LangBot 进程和配置的端口绑定。端口冲突或进程重启会中断公共 MCP 端点，直到代理指向新的活动网关。
- 将网关置于 HTTPS 后面，避免记录或暴露运行令牌。将 `langbot-assets-token-ttl` 调整到仍能覆盖预期 Dify 工具延迟的最小值。

## 工作流输入

通过 `ctx.adapter.extra.params` 传递工作流输入：

```python
# Runner uses adapter params as Dify inputs
inputs = dict((ctx.adapter.extra or {}).get("params") or {})
```

旧版输入变量派生自上下文：

| 变量 | 来源 |
| --- | --- |
| langbot_user_message_text | `ctx.input.to_text()` |
| langbot_session_id | `ctx.conversation.session_id` 或 `ctx.run_id` |
| langbot_conversation_id | `ctx.state.conversation.get("external.conversation_id")`（当为 Dify UUID 时） |
| langbot_msg_create_time | `ctx.adapter.extra.params["msg_create_time"]`（如果提供） |

## 使用示例

### 带状态会话的聊天/Agent 模式

LangBot host 提供状态快照：

```python
ctx = RunnerContext(
    run_id="run_001",
    input=AgentInput(text="Hello"),
    config={
        "base-url": "https://api.dify.ai/v1",
        "api-key": "app-xxx",
        "app-type": "chat",
    },
    state=AgentRunState(
        conversation={"external.conversation_id": "4f4f8c1b-b1f4-4c9f-9e9f-0f144af69f10"},
    ),
    params={},
)
```

Runner 将 Dify UUID 用作 Dify 对话 ID，保持会话连续性。

### 自定义输入的工作流模式

```python
ctx = RunnerContext(
    run_id="run_002",
    input=AgentInput(text="Process this"),
    config={
        "base-url": "https://api.dify.ai/v1",
        "api-key": "app-yyy",
        "app-type": "workflow",
    },
    params={
        "custom_var": "value1",
        "workflow_input": "data",
    },
)
```

Runner 将 `params` 传给 Dify 工作流输入。

## 被替换的 Runner

从 LangBot 中的 `dify-service-api` 迁移而来。

### 主要变更

1. **配置仅为静态**：配置中没有 `conversation_id`
2. **通过协议维护状态**：使用 `ctx.state` 和 `state.updated`
3. **通过适配器参数提供输入**：使用 `ctx.adapter.extra.params` 提供工作流输入
4. **作用域状态**：`external.conversation_id` 使用 `scope="conversation"`

### 服务商身份兼容性（`user-id-source`）

这是每条流水线的 Runner 参数，而非插件全局配置。`sender` 仍为默认值。
如果 `sender` 运行缺少 Host actor 或其为空，则在任何上游请求前拒绝，而非为每次运行生成服务商用户；需要对话作用域服务商用户时，显式选择 `legacy-session`。
在流水线跨整个群组共享上下文的群组中（Host `conversation.session_id` = `group_<group id>`），`sender` 使用该群组会话作为服务商用户，因为 Dify 将对话绑定到其 `user`，所有成员必须续接同一个对话。
对于每成员群组上下文（`groupmember_...`）及私聊，`sender` 则为消息发送者。
显式选择 `legacy-session` 时，仅使用可信 Host 运行上下文来保留原生服务商身份；
身份缺失在任何上游请求前失败，永不回退到发送者或业务参数。
`legacy-session` 使用 `conversation.launcher_type`（`group`/`person`）加 `_` 再加完全匹配的 `conversation.launcher_id`。
Host 必须将原生 Query.session launcher 投影到这些字段，包括交互/恢复运行。
对于聊天消息，应升级省略这些字段的旧 Host。

对于没有 launcher 的计划对话，`legacy-session` 使用 Host 的 `delivery.reply_target` 中的群组或个人。
普通消息和恢复的交互仍需要 launcher。

服务商的对话/会话持久化仍归 Runner 所有。配置迁移不导入旧对话 ID、线程、会话记录、待处理表单或文件；
应完成/取消待处理工作，或者另外授权状态迁移。变更已有存储的服务商对话身份需要明确的重置/迁移决策。

## 专用运行时部署位置

此版本未签名并且采用专用运行时。[SHARED_RUNTIME.md](SHARED_RUNTIME.md) 中的历史共享运行时说明不赋予共享 worker 资格。
