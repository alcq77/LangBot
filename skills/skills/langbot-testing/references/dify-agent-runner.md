# Dify Runner

通过 LangBot WebUI 验证 `langbot-team/DifyAgent` 时，参考本文档。

## 准备 Dify

- 使用目标 Dify 应用的 Dify Service API 密钥。不要在报告中打印密钥。
- 对于 Dify Agent Chat 应用，把 LangBot 的 `app-type` 配置为 `agent`。
- Dify Agent Chat Service API 可能会以 `Agent Chat App does not support blocking mode` 拒绝直接的
  `blocking` 模式；直接诊断时应使用流式模式。

## LangBot 配置

1. 打开 `LANGBOT_FRONTEND_URL`。
2. 进入 `Processors`（处理器），打开目标聊天。
3. 打开 `Configuration > AI`（配置 > AI）。
4. 选择 Runner `Dify`。
5. 配置：
   - `Base URL`（基础地址）：通常为 `https://api.dify.ai/v1`
   - `App Type`（应用类型）：Dify Agent Chat 应用选择 `Agent`
   - `API Key`（API 密钥）：Dify Service API 密钥
   - `Base Prompt`（基础提示词）：使用简短且中性的提示词，除非用例要求特定提示词
   - `Timeout`（超时）：通过代理测试时至少为 `60`
6. 保存后再使用调试聊天。

## 调试聊天检查

发送一条含唯一哨兵标记的提示词：

```text
Reply exactly with LANGBOT_DIFY_<date_or_random> and nothing else.
```

只有满足以下条件才算通过：

- 界面显示一条含哨兵标记的 `Bot` 消息。
- WebSocket 历史或 DOM 检查确认标记位于助手/机器人消息中，而非仅出现在用户消息中。
- 后端日志显示请求完成，例如 `HTTP Request: POST https://api.dify.ai/v1/chat-messages "HTTP/1.1 200 OK"`
  和 `Conversation(0) Streaming completed`。

## 诊断

- `GET /api/v1/pipelines/{uuid}` 可用于确认保存的 Runner ID 为 `plugin:langbot-team/DifyAgent/default`，
  且 Runner 配置包含 `app-type`、`base-url` 和 `api-key`。
- 直接调用 Dify 流式 API 仅用于区分 Dify 凭据无效与 LangBot Runner 问题。
- 如果调试聊天返回 `Agent runner execution failed`，先检查后端日志，再修改界面设置。

## 已知故障特征

- `AttributeError: 'ActorContext' object has no attribute 'type'`：Runner 代码读取了旧的行动主体字段；
  参见故障排查 `agent-runner-actor-context-fields`。
- 多个 Runner 选项显示为 `默认`：组件标签含义不清；参见故障排查 `ambiguous-runner-default-label`。
