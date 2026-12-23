# n8n 工作流 Agent

以 LangBot Runner 方式运行 n8n 工作流 Webhook。

[简体中文](readme/README_zh_Hans.md) · [日本語](readme/README_ja_JP.md)

## 文件

对于已授权附件，JSON 请求保留 `attachments` 元数据，并增加 `binary[ref]`，
其中包含 `data`（base64）、`fileName` 和 `mimeType`。
例如，n8n Code 节点可以返回 `[{ json: {}, binary: $json.body.binary }]`，把文件传给使用 n8n 二进制数据的节点。
请求最多 20 个文件，单文件 10 MiB，总计 50 MiB。
仅需引用（包括使用现有 LangBot 网关读取文件）的工作流可设置 `input-files-enabled=false`。

如需回传工作簿，在 n8n 的 **Respond to Webhook** 节点选择 **Binary File**，
通过 `Content-Disposition: attachment; filename="summary.xlsx"` 命名文件。
Runner 读取响应字节（最多 10 MiB），获授权时发送到原会话。
小文件也可以通过 JSON 响应返回，例如 `{"binary":{"out":{"fileName":"summary.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","data":"<base64>"}}}`；
仍适用现有 1 Mi 字符的 JSON 响应上限。n8n 存储 ID 不能作为内联字节读取。
设置 `output-files-enabled=false` 可禁用文件回复。`response-handling=ignore` 仍然关闭响应而不读取正文。

## 运行器 ID

`plugin:langbot-team/N8nAgent/default`

## 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| webhook-url | string | 是 | '' | n8n Webhook URL |
| auth-type | select | 是 | none | 认证类型（none/basic/jwt/header） |
| basic-username | string | 否 | '' | Basic 认证用户名 |
| basic-password | secret | 否 | '' | Basic 认证密码 |
| basic-encoding | select | 否 | utf-8 | `utf-8` 保持插件默认值；`latin1` 保留原生非 ASCII Basic 凭据 |
| jwt-secret | secret | 否 | '' | JWT 密钥 |
| jwt-algorithm | string | 否 | HS256 | JWT 算法 |
| header-name | string | 否 | '' | 自定义请求头名称 |
| header-value | secret | 否 | '' | 自定义请求头值 |
| advanced-settings | boolean | 否 | false | 展示超时及响应映射控件 |
| timeout | integer | 否 | 120 | 请求超时（秒） |
| output-key | string | 否 | response | 响应输出键 |
| response-handling | select | 否 | reply | `reply` 转发 HTTP 200 输出；`ignore` 接受任意 HTTP 2xx，不读取或转发正文 |
| langbot-assets-enabled | boolean | 否 | false | 为每次运行注册短期 LangBot 资源令牌并注入 Webhook 载荷 |
| langbot-assets-gateway-host | string | 否 | 0.0.0.0 | 本地 LangBot 资源网关主机 |
| langbot-assets-gateway-port | integer | 否 | 8765 | 本地 LangBot 资源网关端口 |
| langbot-assets-gateway-request-timeout | integer | 否 | 60 | 单次网关工具调用超时 |
| langbot-assets-token-ttl | integer | 否 | 3600 | 每次运行令牌的有效期（秒） |
| langbot-assets-input-name | string | 否 | langbot_asset_run_token | 接收运行令牌的 Webhook 载荷字段 |

## 响应处理及原生运行器迁移

- `reply` 为默认模式，要求 HTTP 200。解析流式 `item`/`end` 对象、配置的 JSON `output-key` 或纯文本。
  没有该键的 JSON 对象完整序列化，数组回退为原文本。
- `ignore` 等待 HTTP 响应头，接受**全部 2xx 状态码**，不读取正文即关闭响应，并且不回复聊天消息。
  这**不是**后台发出即返回：应将 n8n Webhook 配置为 **Respond Immediately（立即响应）**。
  非 2xx 响应及超时仍会导致失败。
- `timeout`（默认 120 秒）限制整个 Webhook 请求，包括响应头及正文，并独立于 HTTPX 每阶段超时限制。
  回复数据上限为 1,048,576 字符，与原生 Runner 的运行时限制一致。
- 忽略响应时，受理后立即结束运行并撤销资源令牌，因此后台工作流**不能**继续使用本次运行的 LangBot 资源。
  除非已显式授权回调并且确认它在 Webhook 响应之前完成，否则保持 `langbot-assets-enabled=false`。

配置从 `ai.n8n-service-api` 移至 `ai.runner_config["plugin:langbot-team/N8nAgent/default"]`；
这是流水线 Runner 配置，而非插件实例设置。所有 11 个原生字段保留名称，包括 `response-handling`。
占位 Webhook URL 不再是默认值：必须明确提供有效 URL。
认证仍支持 none/Basic/JWT/自定义请求头，JWT 使用 `sub=n8n-webhook`，有效期一小时。
密钥不裁剪。错误正文及异常详情有意不回显到聊天或日志；请使用 n8n 服务的诊断功能调查错误。

原生 aiohttp Basic 认证使用 Latin-1，HTTPX 默认使用 UTF-8。
现在通过 `basic-encoding` 支持两者。现有插件设置保留默认 `utf-8`；
保留原生 Basic 认证字节时使用 `latin1`，特别是非 ASCII 凭据。
ASCII 凭据在两种编码下生成相同字节。不假设编码差异是安全改进。

保留现代 Host/SDK 架构，并明确以下差异：

- 插件逐项流式发送，不再按原生每八条批量发送；Host 投递决定通道如何显示分片。
  增量 UTF-8 解码保留跨网络数据包的分割字符。
- 空 **reply** 输出仍是明确失败 `n8n.empty_response`，而不是原生空消息；**ignore** 模式绝不会因空输出失败。
- `msg_create_time` 始终存在（默认空字符串），保留提供的值，包括零。
  业务参数来自 `ctx.adapter.extra.params`，而非旧版不受限制的 `query.variables` 对象。
- `external.conversation_id` 和 `external.session_id` 存放在 Host 会话状态中；
  生成的 ID 不会自动复用原生会话 UUID。`user_id` 仍从 SDK actor 派生，而原生使用发起者/聊天身份。
  **这些属于身份/作用域变化，而非已证明的安全改进。**
  既有工作流需要显式执行带作用域的状态/身份迁移或获得批准的重置；
  本变更不会迁移状态，也不声称远程会话能够连续运行。
- 适配器参数不可覆盖保留的身份字段。不会自动跟随 HTTP 重定向，请配置最终 Webhook URL。
- 不恢复原生历史/最大轮数循环：原生 n8n 发送的是当前输入，并非本地 Agent 历史。
  Host 历史、工具与知识回调属于独立的显式启用能力；迁移不得静默启用它们。

## 通过 n8n MCP Client Tool 回调 LangBot 资源

n8n 可通过 SDK 资源网关回调 LangBot 资源，机制与 Dify Runner 相同。
该网关是运行令牌授权的 MCP 服务（`POST /mcp`，JSON-RPC），暴露本次运行已授权的 LangBot 工具：
`langbot_list_assets`、`langbot_get_current_event`、`langbot_history_page`、
`langbot_retrieve_knowledge`、`langbot_get_tool_detail` 与 `langbot_call_tool`。

### 工作原理

1. 当 `langbot-assets-enabled` 为 true，Runner 在调用 Webhook 前注册短期运行作用域令牌，
   将其注入 Webhook 载荷中的 `langbot-assets-input-name`（默认 `langbot_asset_run_token`）字段。
2. n8n 工作流消费 Webhook，读取字段并在每次 LangBot MCP 工具调用时将其作为 `run_token` 参数传递。
3. 运行结束时 Runner 移除令牌。网关拒绝无有效令牌的工具调用。

网关接受通过 `Authorization: Bearer` 请求头或 `run_token` 工具调用参数传递的令牌。
因为 n8n 凭据是静态的，无法携带逐次运行的请求头，所以采用 **`run_token` 参数**方式（与 Dify 相同）。

### 构建 n8n 工作流

Webhook 背后的 n8n 工作流必须使用 **AI Agent** 节点，并连接 **MCP Client Tool** 节点：

1. **Webhook** 触发节点：接收 LangBot 载荷，包括 `langbot_asset_run_token`。
   最后一个节点完成时响应，使资源回调发生在请求时间窗口内（令牌撤销前）。
2. **MCP Client Tool** 节点（n8n 版本 >= 1.2，`defaultVersion` 1.3）：
   - 传输方式：**HTTP Streamable**。
   - 端点：指向网关 `/mcp` 的公网 URL，例如 `https://example.com/mcp`。
   - 认证：**None（无）**，令牌通过工具参数传递，而非请求头。
3. **AI Agent** 节点：挂载 MCP Client Tool。
   在系统提示词中告知 Agent 每次 LangBot 工具调用时传递 `run_token`，例如：

   ```text
   For every LangBot MCP tool call, set run_token exactly to:
   {{ $json.langbot_asset_run_token }}
   Call langbot_list_assets first when you need to discover available LangBot
   assets for the current run.
   ```

4. 在 Webhook 响应中返回 Agent 输出（流式 `type: item`/`end` 分片，或以 `output-key` 为键的 JSON 对象）。

   流式 `type: error` 分片会令运行以错误码 `n8n.workflow_error` 失败。
   之前已发送的流式文本可能继续在流式通道中可见。

### 配置 LangBot

在 LangBot 流水线上选择 n8n Runner 并设置：

```text
webhook-url = <your n8n webhook URL>
auth-type = none
timeout = 120
langbot-assets-enabled = true
langbot-assets-gateway-host = 0.0.0.0
langbot-assets-gateway-port = 8765
langbot-assets-gateway-request-timeout = 60
langbot-assets-token-ttl = 3600
langbot-assets-input-name = langbot_asset_run_token
```

n8n MCP Client Tool 节点配置的公网 MCP 端点必须指向同一个网关实例。
Runner 只将短期令牌注入 Webhook 载荷，不会创建或更新 n8n MCP Client Tool 节点。

### 限制

- n8n Cloud（以及任何无法访问 `localhost` 的 n8n）需要为网关 `/mcp` 提供公网 HTTPS URL。
  临时隧道 URL 仅用于测试。
- 运行令牌短期有效且限定于本次运行，只在 LangBot 调用 Webhook 时注入，并在运行完成时撤销。
  工作流必须在 Webhook 请求期间完成资源回调。
- 网关仅暴露本次运行允许的资源：当前事件、历史分页、知识检索、工具详情和工具调用。
- n8n 的 MCP Client Tool 使用官方 MCP SDK（`StreamableHTTPClientTransport`）。
  配置时与网关验证一次 `initialize` + `tools/list` 握手。

## 旧版 Runner

从 LangBot 中的 `n8n-service-api` 迁移而来。

### 服务商身份兼容（`user-id-source`）

流水线级 Runner 参数，而非插件全局配置。`sender` 仍为默认。
若 `sender` 运行缺少 Host 行动主体或其值为空，则在任何上游请求前拒绝，
而非生成逐次运行的服务商用户；如需会话作用域的服务商用户，请显式选择 `legacy-session`。
显式 `legacy-session` 仅使用可信 Host 运行上下文来保留原生服务商身份；
身份缺失时在任何上游请求前失败，不回退至发送者或业务参数。
`legacy-session` 使用 `conversation.launcher_type`（`group`/`person`）加 `_`，再加原样的
`conversation.launcher_id`。Host 必须将原生 Query.session 发起者投影到这些字段，包括交互和恢复运行。
对于不为聊天消息提供这些字段的旧 Host，请升级。

无发起者的定时会话中，`legacy-session` 使用 Host 的 `delivery.reply_target` 中的群组或个人。
普通消息及恢复的交互仍需发起者。

服务商会话持久化仍由 Runner 负责。配置迁移不会导入旧会话 ID、线程、对话记录、待处理表单或文件；
请完成或取消待处理工作，或单独授权状态迁移。修改存储的已有服务商会话身份需显式决定重置或迁移。

## 专属运行时部署

本版本未签名且为专属运行方式。[SHARED_RUNTIME.md](SHARED_RUNTIME.md) 中的历史共享运行说明不授予共享工作进程资格。
