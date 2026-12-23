# Coze Agent

> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

`remove-think` 是严格布尔值（默认 `false`）。将其设置为 `true` 可隐藏推理字段及 `<think>` 块，
包括拆分在不同流式片段中的分隔符；答案文本及工具调用内容仍保留。

以 LangBot Runner 方式运行 Coze 机器人。

## 运行器 ID

`plugin:langbot-team/CozeAgent/default`

## 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| api-key | secret | 是 | '' | Coze API 密钥 |
| bot-id | string | 是 | '' | 机器人 ID |
| api-base | string | 是 | https://api.coze.cn | 可信 HTTP(S) API 基础地址（中国、全球或自定义路径前缀） |
| advanced-settings | boolean | 否 | false | 展示历史与超时调优控件 |
| auto-save-history | boolean | 否 | true | 自动保存会话历史 |
| timeout | number | 否 | 120 | 请求超时（秒） |
| langbot-assets-enabled | boolean | 否 | false | 为每次运行注册短期 LangBot 资源令牌，并通过 custom_variables 传递 |
| langbot-assets-gateway-host | string | 否 | 0.0.0.0 | 本地 LangBot 资源网关主机 |
| langbot-assets-gateway-port | integer | 否 | 8765 | 本地 LangBot 资源网关端口 |
| langbot-assets-gateway-request-timeout | integer | 否 | 60 | 单次网关工具调用超时 |
| langbot-assets-token-ttl | integer | 否 | 3600 | 每次运行的令牌有效期（秒） |
| langbot-assets-input-name | string | 否 | langbot_asset_run_token | 接收运行令牌的 custom_variables 键 |

## 能力

- `streaming`：支持
- `multimodal_input`：支持

## 通过 Coze MCP 回调 LangBot 资源

Coze 机器人可以通过 SDK 资源网关回调 LangBot 资源，机制与 Dify Runner 相同。
该网关是运行令牌授权的 MCP 服务（`POST /mcp`，JSON-RPC），暴露本次运行已授权的 LangBot 工具：
`langbot_list_assets`、`langbot_get_current_event`、`langbot_history_page`、
`langbot_retrieve_knowledge`、`langbot_get_tool_detail` 和 `langbot_call_tool`。

### 工作原理

1. 当 `langbot-assets-enabled` 为 true，Runner 在调用机器人前注册短期运行作用域令牌，
   并通过 Coze 的 `custom_variables` 以 `langbot-assets-input-name` 为键传递
   （默认 `langbot_asset_run_token`）。
2. 机器人提示词将其作为 `{{langbot_asset_run_token}}` 引用，
   并在每次 LangBot MCP 工具调用中作为 `run_token` 参数传递。
3. 运行结束时 Runner 移除令牌。网关拒绝无有效令牌的工具调用。

网关接受通过 `Authorization: Bearer` 请求头或 `run_token` 工具调用参数传递的令牌。
此处采用 **`run_token` 参数**方式。

### 配置 Coze

1. 将 LangBot 资源网关添加为机器人上的 MCP 插件/工具，URL 指向网关 `/mcp`
   （Coze Cloud 使用公网 HTTPS URL）。
2. 声明机器人变量 `langbot_asset_run_token`（与 `langbot-assets-input-name` 匹配），
   使 `custom_variables` 能够填充它。
3. 在机器人提示词中，要求每次 LangBot MCP 工具调用均将 `{{langbot_asset_run_token}}` 作为
   `run_token` 传入，需要发现当前运行资源时先调用 `langbot_list_assets`。

### 配置 LangBot

选择 Coze Runner 并设置：

```text
api-key = <Coze API key>
bot-id = <bot id>
api-base = https://api.coze.cn
langbot-assets-enabled = true
langbot-assets-gateway-host = 0.0.0.0
langbot-assets-gateway-port = 8765
langbot-assets-token-ttl = 3600
langbot-assets-input-name = langbot_asset_run_token
```

### 限制

- Coze Cloud 无法访问 `localhost`；网关 `/mcp` 端点需使用公网 HTTPS URL。
- 运行令牌短期有效且限定于当前运行，机器人必须在聊天运行期间完成资源回调。
- 网关仅暴露当前运行允许的资源：当前事件、历史分页、知识检索、工具详情和工具调用。
- 机器人必须支持挂载外部 MCP 工具，并将 `custom_variables` 的值转发给工具调用。
  在依赖此能力之前，请在机器人中验证 `tools/list` 握手及端到端令牌传递。

## 旧版 Runner

从 LangBot 中的 `coze-api` 迁移而来。

## 原生运行器迁移说明

自定义 `api-base` 值保留 HTTP(S) 主机、端口及路径前缀；
拒绝含凭据、查询字符串、片段或格式错误的 URL，并且不回显这些值。
仅使用可信管理员配置的端点。 `auto-save-history` 仍默认为 `true`，只接受布尔值。
旧运行时别名 `auto_save_history` 已停用；迁移必须显式映射至 `auto-save-history` 并解决冲突值。
保留持久化服务商会话状态，而不复现原生逐轮重置缺陷。
原生发起者身份与插件行动主体身份的差异仍需在迁移中决定，不声称自动兼容。

`timeout` 默认为 120 秒，必须为有限正数。
生成文字（含隐藏推理）限制为 1 MiB 字符；Coze 和 Tbox 每个上传文件限制为 10 MiB。
从原生 Runner 迁移时，已有远程会话 ID 须显式进行带作用域的导入或重置。
这些源码变更不发布或安装新的插件版本。

### 服务商身份兼容（`user-id-source`）

这是流水线级 Runner 参数，而非插件全局配置。`sender` 仍为默认。
Host 行动主体缺失或为空的 `sender` 运行在任意上游请求前拒绝，而非生成逐次运行的服务商用户；
如需会话作用域的服务商用户，请显式选择 `legacy-session`。
显式 `legacy-session` 仅使用可信 Host 运行上下文保留原生服务商身份；
身份缺失时在任何上游请求之前失败，不回退至发送者或业务参数。
`legacy-session` 使用 `conversation.launcher_type`（`group`/`person`），加 `_`，
再加原样的 `conversation.launcher_id`。Host 必须将 Coze 的 Query 发起者投影至这些字段，包括交互及恢复运行。
若旧 Host 在聊天消息中省略这些字段，请升级。

无发起者的定时会话中，`legacy-session` 使用 Host 的 `delivery.reply_target` 中的群组或个人。
普通消息及恢复后的交互仍需要发起者。

服务商会话持久化仍由 Runner 负责。配置迁移不会导入旧会话 ID、线程、对话记录、待处理表单或文件；
请完成或取消待处理工作，或单独授权执行状态迁移。
修改已存储的服务商会话身份需显式决定重置或迁移。

## 专属运行时部署

此版本未签名且为专属运行方式。[SHARED_RUNTIME.md](SHARED_RUNTIME.md) 中历史共享运行说明不授予共享工作进程资格。

当前运行附件作为字节上传到 Coze，并通过用户消息中的文件 ID 引用。
v3 聊天消息契约定义助手答案为文本。文件详情端点返回上传元数据。答案中的文字链接仍然是文本。
[Coze 消息类型](https://docs.coze.cn/developer_guides_message_type) · [文件详情](https://docs.coze.cn/developer_guides_retrieve_files)

如需回传生成的文件，请在既有启用 langbot-assets-enabled 的网关上配置上游工作流节点，
使用当前 run_token 调用 deliver_output_bytes(filename, content_base64, mime_type, upload_id)。
提供以 base64 编码的选定字节（每文件最多 512 KiB），重试时复用同一 upload_id。
服务商确认完成后，LangBot 将文件投递给已授权的回复目标。
设置 output-files-enabled: false 可禁止文件回传，同时保留其他网关工具。
