# 聊天调试

## 目标

验证聊天能够接收私聊调试消息，并通过配置的前端返回机器人回复。

## 操作路径

1. 打开 `skills/.env` 或用户当前提供的环境中的 `LANGBOT_FRONTEND_URL`。
2. 进入 `Processors`（处理器）。
3. 打开目标流水线。
4. 选择 `Debug Chat`（调试聊天）。
5. 发送一条简短、结果确定的提示词，例如：

   ```text
   请只回复 OK，用于前端调试测试。
   ```

## 成功标准

界面应显示：

- 一条包含提示词的 `User`（用户）消息。
- 一条包含预期回复的 `Bot`（机器人）消息，例如 `OK`。

当提示词本身包含哨兵标记时，不要仅凭 `document.body` 中出现该标记就判定成功。应确认该标记出现在 `Bot`/助手消息、WebSocket 历史条目或后端完成日志中。

针对 `scripts/e2e/pipeline-debug-chat.mjs`，如果提示词含有哨兵标记，应检查
`automation-result.json`。通过时，新出现的助手消息须包含预期文本；
`after_assistant_expected_count` 必须大于
`before_assistant_expected_count`。即使页面正文中该标记的总出现次数足够，
如果只有用户提示词包含该标记，仍判定运行失败。

后端日志应包含：

```text
Processing request from person_websocket...
Streaming completed
```

## 失败标准

以下情况应判定测试失败：

- 只显示用户消息。
- 页面显示 `Agent runner temporarily unavailable`。
- 后端日志包含 `All models failed during streaming setup`。
- 后端日志包含 `Action invoke_llm_stream call timed out`。
- 后端日志包含 `Action list_plugins call timed out`。

若出现这些失败特征，请查阅 `troubleshooting.md`。
