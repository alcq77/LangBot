# DashScope Agent

> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

`remove-think` 是严格布尔值（默认 `false`）。将其设置为 `true` 可隐藏推理字段及 `<think>` 块，
包括拆分在不同流式片段中的分隔符；答案文本及工具调用内容仍保留。

以 LangBot Runner 方式运行阿里云 DashScope 应用。

## 运行器 ID

`plugin:langbot-team/DashScopeAgent/default`

## 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| app-type | select | 是 | agent | 应用类型（agent/workflow） |
| api-key | secret | 是 | '' | DashScope API 密钥 |
| app-id | string | 是 | '' | 应用 ID |
| advanced-settings | boolean | 否 | false | 展示引用格式与超时调优控件 |
| references_quote | string | 否 | 参考资料来自: | 引用的提示文字 |
| timeout | number | 否 | 120 | 请求超时（秒） |
| langbot-assets-enabled | boolean | 否 | false | 为每次运行注册短期 LangBot 资源令牌，并通过 biz_params 传递 |
| langbot-assets-gateway-host | string | 否 | 0.0.0.0 | 本地 LangBot 资源网关主机 |
| langbot-assets-gateway-port | integer | 否 | 8765 | 本地 LangBot 资源网关端口 |
| langbot-assets-gateway-request-timeout | integer | 否 | 60 | 单次网关工具调用超时 |
| langbot-assets-token-ttl | integer | 否 | 3600 | 每次运行的令牌有效期（秒） |
| langbot-assets-input-name | string | 否 | langbot_asset_run_token | 接收运行令牌的 biz_params 键 |

## 能力

- `streaming`：支持

## 通过百炼 MCP 回调 LangBot 资源

DashScope（百炼）智能体应用可通过 SDK 资源网关回调 LangBot 资源，机制与 Dify Runner 相同。
该网关是运行令牌授权的 MCP 服务（`POST /mcp`，JSON-RPC），暴露运行中获授权的 LangBot 工具：
`langbot_list_assets`、`langbot_get_current_event`、`langbot_history_page`、
`langbot_retrieve_knowledge`、`langbot_get_tool_detail` 和 `langbot_call_tool`。

### 工作原理

1. 当 `langbot-assets-enabled` 为 true，Runner 在调用应用前注册短期运行作用域令牌，
   并通过 DashScope 的 `biz_params` 以 `langbot-assets-input-name` 为键传递令牌
   （默认 `langbot_asset_run_token`）。这适用于 `agent` 和 `workflow` 两种应用类型；
   资源回调需采用 **agent** 应用类型（工具调用）。
2. 百炼应用引用该值（例如通过绑定到 `biz_params` 的提示词/插件变量），
   并在每次 LangBot MCP 工具调用时作为 `run_token` 参数传递。
3. 运行结束后 Runner 移除令牌。网关拒绝无有效令牌的工具调用。

网关接受通过 `Authorization: Bearer` 请求头或 `run_token` 工具调用参数传递的令牌。
此处使用 **`run_token` 参数**方式。

### 配置百炼

1. 在百炼智能体应用中，将 LangBot 资源网关挂载为 MCP 服务。
   URL 指向网关 `/mcp`（百炼 Cloud 使用公网 HTTPS URL）。
2. 添加一个绑定到 `biz_params.langbot_asset_run_token` 的应用输入或变量。
3. 在应用提示词中，要求 Agent 每次调用 LangBot MCP 工具均将该值作为 `run_token` 传入，
   并在需要发现当前运行资源时先调用 `langbot_list_assets`。

### 配置 LangBot

选择 DashScope Runner 并设置：

```text
app-type = agent
api-key = <DashScope API key>
app-id = <百炼 app id>
langbot-assets-enabled = true
langbot-assets-gateway-host = 0.0.0.0
langbot-assets-gateway-port = 8765
langbot-assets-token-ttl = 3600
langbot-assets-input-name = langbot_asset_run_token
```

### 限制

- 百炼 Cloud 无法访问 `localhost`；网关 `/mcp` 端点需要公网 HTTPS URL。
- 运行令牌短期有效且限定于当前运行，应用必须在本次运行期间完成资源回调。
- 网关仅暴露当前运行允许的资源：当前事件、历史分页、知识检索、工具详情和工具调用。
- 百炼应用必须支持挂载外部 MCP 服务，并将 `biz_params` 的值转发给工具调用。
  在依赖该能力前，请在百炼应用中验证 `tools/list` 握手及端到端令牌传递。

## 旧版 Runner

由 LangBot 中的 `dashscope-app-api` 迁移而来。

## 原生运行器迁移说明

`remove-think=true` 也会在 Agent 请求中发送 `enable_thinking=false` 和 `has_thoughts=false`。
工作流输出接受 `workflow_message.message.content` 或原生 `text` 回退，不重复返回两者。
规范的引用前缀字段是 `references_quote`；旧的初始键 `references-quote` 原生 Runner 不会读取，
现已废弃（迁移时显式修复）。工作流业务输入来自 `ctx.adapter.extra.params`。
服务商会话保留在带作用域的 `external.conversation_id` 状态中。

`timeout` 默认为 120 秒，必须为有限正数。
生成文字（包括隐藏推理）限制为 1 MiB 字符；Coze 和 Tbox 每个上传文件限制为 10 MiB。
从原生 Runner 迁移时，已有远程会话 ID 须显式进行带作用域的导入或重置。
这些源码变更不发布或安装新的插件版本。

## 专属运行时部署

此版本未签名且为专属运行方式。[SHARED_RUNTIME.md](SHARED_RUNTIME.md) 中的历史共享运行说明不授予共享工作进程资格。

对于启用视觉能力的 Agent 应用，Runner 将 Host 批准的 PNG、JPEG、GIF 及 WebP 原件以数据 URL 形式
放入 Application API 的 image_list（合计 10 MiB）。工作流模式保留已配置的业务输入。
此适配器不会将任意文档上传到百炼工作区：文档问答需要文件上传租约及会话文件 ID。
来自 Agent 2.0 工具的下载链接及工作流专属 JSON 作为应用内容返回。知识库文档引用用于标识来源。
[Application API](https://help.aliyun.com/en/model-studio/new-agent-application-api-reference) · [文档问答](https://help.aliyun.com/en/model-studio/file-q-a)

如需回传生成的文件，请在既有启用 langbot-assets-enabled 的网关上配置上游工作流节点，
使用当前 run_token 调用 deliver_output_bytes(filename, content_base64, mime_type, upload_id)。
提供以 base64 编码的选定字节（每文件最多 512 KiB），重试时复用同一 upload_id。
服务商确认完成后，LangBot 将文件投递给已授权的回复目标。
设置 output-files-enabled: false 可禁止文件回传，同时保留其他网关工具。
