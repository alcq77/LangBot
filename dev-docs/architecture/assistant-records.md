# 工作区助手轮次记录

工作区助手会话的每一轮（一次 `AssistantService.turn` 调用：消息、批准、设置选择或继续执行）
都会在 `assistant_turns` 中留下单条记录，以便审查会话并改进助手。
记录不会自行离开实例：自托管 LangBot 没有上传路径；
LangBot Cloud 可能将其用于改进助手（设置界面已说明）。

## 记录所含内容

| 列 | 含义 |
| --- | --- |
| `conversation_uuid`、`account_uuid`、`revision`、`kind` | 会话与成员、该轮运行时的会话修订版本及发起方式（`message` / `approval` / `choice` / `continue`）。 |
| `started_at`、`ended_at`、`status`、`error` | 实际时间及该轮结束时的会话状态/错误码。 |
| `model_uuid`、`model_name`、`input_tokens`、`output_tokens` | 模型及累计 token 用量。 |
| `prompt_version`、`tools_version` | 模型最后看到的系统提示词（含沙箱说明）与工具列表的 12 位十六进制指纹；提示词或工具变化后可按其分组分析记录。 |
| `steps` | 模型调用（`model`、`status`、`error`、`ms`、`first_event_ms`、`attempts`、token），随后是工具调用（`name`、`operation_id`、`status` 为 ok/error/denied、`ms`；执行前拒绝的调用中 `ms` 为 null）。 |
| `messages` | 该轮新增消息，工具结果**不截断**（密钥脱敏，最多 512 000 字符）；会话自身保留 16 000 字符预览。 |
| `feedback`、`feedback_note`、`feedback_at` | 成员对该轮的点赞/点踩及可选备注。 |

`assistant_conversations.messages` 中的消息携带 `turn` 键，使 WebUI 可附加反馈；
`assistant_context._for_model` 在信息发送到任何服务商前移除该键。
Token 用量来自 `request_policy.llm_call_observer`，这是请求器在每次调用时报告的上下文变量
（助手不经过流水线查询即调用模型，所以监控此前无法观察这些调用）。
记录写入失败仅记日志，绝不会使该轮失败。

## 保留、导出与反馈

- 工作区元数据 `assistant_record_retention_days`（0 = 保留至删除，默认值，也是增加该表之前的行为；1–3650）。
  共享维护循环每小时删除超过该期限的轮次及未运行会话。
  缩短保留期限需要在 UI 中确认，因为这会删除每个成员的历史。
- 操作（`assistant_operations.py`，账户主体，暴露方式 `none`）：
  `assistant.records.settings.get`（resource.view）、`assistant.records.settings.update`（workspace.update，危险风险级别）、
  `assistant.records.export`（workspace.update；分页、最早优先、`next` 游标）。
  HTTP：`GET/PUT /api/v1/assistant/records/settings`，
  `GET /api/v1/assistant/records/export?since=&until=` 流式返回 JSON Lines。
- 反馈仍在会话路由上：`POST /api/v1/assistant/conversations/<id>/feedback {turn, rating: up|down|null, note}`；
  只有会话所有者可以评价。`GET /api/v1/assistant/conversations/<id>` 返回
  `feedback: {turn: {rating, note}}`。
- 导出包括工作区所有成员的会话；管理员可以在 UI 查看这一说明。
  导出身份仅含 `account_uuid`。
