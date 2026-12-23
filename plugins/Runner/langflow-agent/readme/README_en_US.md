# Langflow Agent

> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

Tweaks 必须为 JSON 对象（JSON 字符串或对象）。缺失、null、空值或仅含空白的输入表示没有覆盖设置。
无效 JSON 及其他值将返回 `langflow.config_invalid`，且不会记录载荷。
仅含空白的输入是插件提供的便利处理；原生 Langflow 会拒绝。
会话历史继续通过 `external.session_id` 持久化；迁移不会恢复原生每次请求创建新会话的行为。

以 LangBot Runner 方式运行 Langflow 工作流。

## 聊天中的文件收发

如需接收原件，将 `input-file-component` 配置为工作流 Read File 组件的 ID，例如 `File-a1b2`。
Runner 将已授权的文件上传至该工作流，并用返回的存储路径填充组件的 `path` 列表。
如需回传文件，请令 Chat Output 组件返回助手 Message，其 `files` 为该工作流文件存储中的路径。
Runner 读取当前执行中与同一工作流、同一会话关联的最终 Machine 消息。
任意本地服务器文件名或 Markdown 链接都无法标识一次 Langflow API 下载。

Host 授予当前运行文件回传权限时，默认开启回传。将 `output-files-enabled` 设置为 false，
即可独立于输入附件关闭回传。文件传输需要支持上述 API 的 SDK 和服务版本。

## 运行器 ID

`plugin:langbot-team/LangflowAgent/default`

## 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| base-url | string | 是 | http://localhost:7860 | Langflow 服务器 URL |
| api-key | secret | 是 | '' | Langflow API 密钥 |
| flow-id | string | 是 | '' | 工作流 ID |
| advanced-settings | boolean | 否 | false | 展示输入、输出及工作流微调选项 |
| input-type | string | 否 | chat | 输入类型 |
| output-type | string | 否 | chat | 输出类型 |
| tweaks | json | 否 | {} | 工作流微调参数 |
| langbot-assets-enabled | boolean | 否 | false | 为每次运行注册短期 LangBot 资源令牌，并通过微调参数注入工作流 |
| langbot-assets-gateway-host | string | 否 | 0.0.0.0 | 本地 LangBot 资源网关主机 |
| langbot-assets-gateway-port | integer | 否 | 8765 | 本地 LangBot 资源网关端口 |
| langbot-assets-gateway-request-timeout | integer | 否 | 60 | 单次网关工具调用超时 |
| langbot-assets-token-ttl | integer | 否 | 3600 | 每次运行令牌的有效期（秒） |
| langbot-assets-input-name | string | 否 | langbot_asset_run_token | 通过 `input_value` 接收运行令牌的工作流组件（名称/ID） |

## 通过 Langflow MCP 工具回调 LangBot 资源

Langflow 可通过 SDK 资源网关回调 LangBot 资源，机制与 Dify Runner 相同。
网关是使用运行令牌授权的 MCP 服务（`POST /mcp`，JSON-RPC），
暴露当前运行获授权的 LangBot 工具：
`langbot_list_assets`、`langbot_get_current_event`、`langbot_history_page`、
`langbot_retrieve_knowledge`、`langbot_get_tool_detail` 及 `langbot_call_tool`。

### 工作原理

1. `langbot-assets-enabled` 为 true 时，Runner 在调用工作流前注册短期运行作用域令牌，通过微调参数注入运行；
   将 `langbot-assets-input-name`（默认 `langbot_asset_run_token`）所指定组件的 `input_value` 设置为令牌。
2. 工作流 Agent 读取该值，并在每次 LangBot MCP 工具调用时将其作为 `run_token` 参数传递。
3. 运行结束时 Runner 移除令牌。网关拒绝不具有有效令牌的工具调用。

网关接受通过 `Authorization: Bearer` 请求头或 `run_token` 工具调用参数传递的令牌。
此处采用 **`run_token` 参数**方式。

### 构建工作流

1. 添加 **Text Input（文本输入）** 或类似组件，其名称/ID 与 `langbot-assets-input-name` 匹配。
   Runner 每次运行都会把该组件的 `input_value` 设为令牌（默认值保持为空）。
2. 添加 **MCP Tools / MCP Connection（MCP 工具/连接）** 组件：
   - 传输方式：streamable HTTP。
   - URL：指向网关 `/mcp` 的公网 URL，例如 `https://example.com/mcp`。
3. 添加 **Agent** 组件、挂载 MCP 工具，将令牌组件连接至 Agent，使其指令要求在每次 LangBot 工具调用时传递
   `run_token`，例如：

   ```text
   For every LangBot MCP tool call, set run_token exactly to the provided
   LangBot run token. Call langbot_list_assets first to discover available
   LangBot assets for the current run.
   ```

### 配置 LangBot

选择 Langflow Runner 并设置：

```text
base-url = http://localhost:7860
api-key = <Langflow API key>
flow-id = <flow id>
langbot-assets-enabled = true
langbot-assets-gateway-host = 0.0.0.0
langbot-assets-gateway-port = 8765
langbot-assets-token-ttl = 3600
langbot-assets-input-name = langbot_asset_run_token
```

工作流中 MCP 组件的公网 MCP URL 必须指向同一网关实例。
Runner 仅通过工作流微调参数注入短期令牌，不会创建或更新工作流的 MCP 组件。

### 限制

- 远端/云端 Langflow 若无法访问 `localhost`，则需要为网关 `/mcp` 端点配置公网 HTTPS URL。
- 运行令牌短期有效且限定于当前运行；工作流必须在本次运行内完成资源回调。
- 网关仅暴露当前运行允许的资源：当前事件、历史分页、知识检索、工具详情及工具调用。
- 工作流必须存在名称/ID 匹配 `langbot-assets-input-name` 的组件，微调参数才能成功注入，否则令牌无法到达 Agent。
  配置时，请向网关验证 `tools/list` 握手。

## 旧版 Runner

从 LangBot 中的 `langflow-api` 迁移而来。

## 专属运行时部署

此版本未签名且为专属运行方式。[SHARED_RUNTIME.md](SHARED_RUNTIME.md) 中历史共享运行时说明不授予共享工作进程资格。
