# EBA 适配器迁移记录

本目录记录基于事件的 Agent 架构的适配器级迁移详情。每份适配器文档应紧贴实现，并回答四个问题：

1. 适配器结构有哪些变化。
2. 哪些配置字段是必需的。
3. 支持哪些事件及 API。
4. 哪些内容已完成端到端验证。

## 适配器文档

通用验收清单：[EBA 适配器验收清单](./acceptance-checklist.md)

当前验收报告：[EBA 适配器验收报告](./acceptance-report.md)

| 适配器 | 状态 | 文档 |
|---------|--------|----------|
| Telegram | 已迁移；部分插件 E2E，已验证真实 UI 入站图片/文件 | [Telegram](./telegram.md) |
| Discord | 已迁移；部分插件 E2E，入站媒体仍有覆盖缺口 | [Discord](./discord.md) |
| OneBot v11 / aiocqhttp | 已迁移；Matcha UI 加协议级多组件覆盖 | [OneBot v11 / aiocqhttp](./aiocqhttp.md) |
| 钉钉 | 已迁移；部分插件 E2E，已验证真实 UI 入站图片/文件；群聊仍有缺口 | [钉钉](./dingtalk.md) |
| Lark / 飞书 | 已迁移；部分真实文本 E2E，入站媒体仍有缺口 | [Lark / 飞书](./lark.md) |
| 企业微信 | 已迁移；已验证私聊文本插件 E2E，媒体/群聊仍有缺口 | [企业微信](./wecom.md) |
| 企业微信机器人 | 已迁移；已验证私聊文本及出站/API 插件 E2E，反馈/群聊仍有缺口 | [企业微信机器人](./wecombot.md) |
| 公众号 | 已迁移；已验证私聊文本插件 E2E，不支持主动出站消息 | [公众号](./officialaccount.md) |
| QQ 官方 API | 已迁移；WebSocket 入站到达 LangBot，模型配置阻止回复 | [QQ 官方 API](./qqofficial.md) |
| Slack | 已迁移；已验证私聊文本及出站/API 插件 E2E | [Slack](./slack.md) |
| 微信客服 | 已迁移；已验证客户侧 UI 文本插件 E2E，入站媒体及真实平台 API 覆盖待完成 | [微信客服](./wecomcs.md) |
| Kook | 已迁移；仅有单元/模拟转换器及 API 覆盖，真实验收待完成 | [Kook](./kook.md) |
| WhatsApp | 社区维护；单元测试覆盖 | [WhatsApp](./whatsapp.md) |
| Zalo Bot | 社区维护；模拟 API 协议 E2E 加单元覆盖，真实 Zalo 投递待完成 | [Zalo Bot](./zalo.md) |

## 原生流式：群回复的首帧

Core 将发送者提及（`At`）及回复设置（`quote_origin`）传给适配器。即使适配器无法呈现任一选项，也保持原生流式开启。下表描述适配器行为，而非真实客户端验证。

| 适配器 | 提及发送者 | 回复原消息 | 可能的适配器改进 |
| --- | --- | --- | --- |
| Discord | 否。预览仅含纯文本。 | 否。首个预览发送时没有消息引用。 | 按请求呈现提及及附加引用。 |
| Lark / 飞书 | 否。初始卡片含占位符，文本更新省略 `At`。 | 无论 `quote_origin` 如何，入站消息的卡片均创建为回复。该设置不控制这个关联。 | 在卡片中呈现提及，并在创建卡片时遵循回复设置。 |

## 平台监听器通知

这些通知观察适配器事件，但不消费它们。可用性取决于上游平台是否向机器人发送对应更新。

| 监听器 | 适配器转换器 |
| --- | --- |
| MessageDeleted | OneBot v11、Discord、Lark、LINE、Slack、微信客服 |
| MessageEdited | Discord、Slack、Telegram |
| MessageReactionReceived | Discord、Lark、QQ 官方、Slack、Telegram、WhatsApp |
| GroupMemberJoined / GroupMemberLeft / BotInvitedToGroup / BotRemovedFromGroup | Discord、Lark、LINE、OneBot v11、QQ 官方、Slack、Telegram |
| GroupMemberBanned | OneBot v11、Telegram |
| BotMuted / BotUnmuted | Telegram |
| FeedbackReceived | 钉钉、企业微信机器人 |
| PlatformSpecificEventReceived | 钉钉、KOOK、Lark、LINE、公众号、OneBot v11、QQ 官方、Slack、Telegram、企业微信、企业微信机器人、微信客服、WhatsApp |

## 文档清单

迁移新适配器时，在此新增一份文档，包含：

- 与适配器 manifest 匹配的配置表。
- 支持的事件列表。
- 支持的通用 API 列表。
- 支持的 `call_platform_api` 操作列表。
- 已知不支持的 API 及原因。
- 真实测试记录，包括平台、频道类型、破坏性操作和剩余风险。
- 清晰区分真实 UI 入站媒体、协议级注入入站媒体及机器人出站媒体。
