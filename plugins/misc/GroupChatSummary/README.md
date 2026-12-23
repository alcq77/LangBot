# GroupChatSummary

使用 LLM 总结群聊消息，再也不用担心错过重要讨论。

## 功能

- **消息收集**: 自动记录所有群聊消息
- **手动总结**: 使用 `!summary` 命令即时获取总结
- **按时间总结**: 总结最近 N 小时的消息
- **LLM 工具**: 当用户问"我错过了什么"时，AI 可以自动调用总结工具
- **自动总结**: 可选，每积累 N 条消息自动触发总结
- **持久存储**: 消息历史在插件重启后不会丢失

## 命令

| 命令 | 说明 |
|------|------|
| `!summary [count]` | 总结最近 N 条消息（默认 100） |
| `!summary hours <N>` | 总结最近 N 小时的消息 |
| `!summary status` | 查看消息缓存状态 |
| `!summary clear` | 清空已存储的消息 |

## 配置

| 选项 | 默认值 | 说明 |
|------|--------|------|
| 最大存储消息数 | 500 | 每个群最多存储的消息数 |
| 默认总结消息数 | 100 | 默认总结的消息数量 |
| 启用自动总结 | 关 | 每 N 条消息自动总结 |
| 自动总结阈值 | 200 | 触发自动总结的消息数 |
| 总结语言 | 中文 | 总结输出的语言 |

## 工作原理

1. 插件监听所有群聊消息，将其保存在内存中并持久化到存储。
2. 触发总结时（命令、工具调用或自动触发），插件格式化消息并发送给已配置的 LLM。
3. LLM 生成结构化总结，包含关键主题、决策和待办事项。

## 示例

```
User: !summary 50
Bot: ⏳ Summarizing 50 messages...
Bot: 📋 Group Chat Summary

**Project Discussion**
- Team decided to use React for the frontend
- Backend API deadline moved to next Friday

**Action Items**
- @Alice: Prepare design mockups by Wednesday
- @Bob: Set up CI/CD pipeline
```

## 共享运行时

`manifest.yaml` 声明 `sharedRuntime: shared-runtime-v1` +
`componentModel: stateless-v1`，因此插件可以部署在多租户共享工作进程中：
每次调用读取配置，消息缓冲区以安装绑定标识为键并按需加载，
分离式自动总结任务在 `on_installation_revoked` 中停止。
详情和已知限制参见 [SHARED_RUNTIME.md](SHARED_RUNTIME.md)。本源码未通过认证。
