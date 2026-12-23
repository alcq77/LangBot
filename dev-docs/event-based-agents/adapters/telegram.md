# Telegram EBA 适配器

## 状态

Telegram 已迁移至 EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/telegram/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
└── types.py
```

适配器注册为 `telegram-omni`。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `token` | 是 | `""` | BotFather 提供的 Telegram Bot API 令牌。 |
| `markdown_card` | 否 | `true` | 是否渲染 Markdown 卡片式回复。 |
| `enable-stream-reply` | 是 | `false` | 是否使用 Telegram 流式回复模式。 |

## 事件

Telegram 声明这些 EBA 事件：

- `message.received`
- `message.edited`
- `message.reaction`
- `group.member_joined`
- `group.member_left`
- `group.member_banned`
- `bot.invited_to_group`
- `bot.removed_from_group`
- `bot.muted`
- `bot.unmuted`
- `platform.specific`

对 `message.received`，适配器仅在 `is_topic_message` 为 true 时，将 `message_thread_id` 转为 `MessageReceivedEvent.thread_id` 中的字符串。
普通回复保持 `thread_id=None`，即使 Telegram 提供 `message_thread_id`。

会话及回复路由与旧版适配器共享 `pkg/platform/telegram_topics.py`。
普通群回复及 General 使用群 ID 进行访问检查。实际话题使用 `<chat>#<thread>`。
可见频道帖子或对其直接评论也保留线程用于交付，而上述标准事件字段仍仅描述话题。
无可见频道帖子的嵌套回复保持在讨论群内。带线程后缀的已保存目标保留其明确目的地。

`platform.specific` 当前用于尚无更具体通用事件类型的 Telegram 专属回调及会话成员更新载荷。

## 通用 API

| API | 状态 | 说明 |
|-----|--------|-------|
| `send_message` | 支持 | 支持文本、图片、文件及混合消息链。 |
| `reply_message` | 支持 | 通过原消息事件支持引用回复。 |
| `edit_message` | 支持 | 使用 Telegram 消息编辑 API。 |
| `delete_message` | 支持 | 在机器人权限允许时删除消息。 |
| `forward_message` | 支持 | 在 Telegram 会话之间转发消息。 |
| `get_group_info` | 支持 | 使用 Telegram 会话元数据。 |
| `get_group_member_list` | 支持 | Telegram 通过 Bot API 仅暴露管理员；返回可用成员集。 |
| `get_group_member_info` | 支持 | 将 Telegram 成员状态映射为 EBA 成员角色。 |
| `get_user_info` | 支持 | 使用 Telegram `get_chat` 获取用户会话元数据。 |
| `upload_file` | 不支持 | Telegram 无独立上传端点；文件作为消息的一部分上传。适配器抛出 `NotSupportedError`。 |
| `get_file_url` | 支持 | 返回 Bot API 文件 URL。测试输出脱敏机器人令牌。 |
| `mute_member` | 支持 | 要求超级群及机器人管理权限。 |
| `unmute_member` | 支持 | 使用当前 `telegram.ChatPermissions` 字段。 |
| `kick_member` | 支持 | 破坏性操作；测试时只应针对一次性用户/机器人运行。 |
| `leave_group` | 支持 | 破坏性操作；应在真实测试结束时运行。 |
| `call_platform_api` | 支持 | 见下文。 |

## 平台专属 API

`call_platform_api(action, params)` 支持：

- `pin_message`
- `unpin_message`
- `unpin_all_messages`
- `get_chat_administrators`
- `set_chat_title`
- `set_chat_description`
- `get_chat_member_count`
- `send_chat_action`
- `create_chat_invite_link`
- `answer_callback_query`

## 真实测试记录

真实探测为：

```bash
uv run python tests/e2e/live_telegram_eba_probe.py --help
```

支持私聊测试、群/超级群测试、管理测试、破坏性测试及仅回调模式。

2026 年 5 月 7 日已验证：

- 私聊消息 API：发送、回复、编辑、删除、转发。
- 私聊媒体 API：图片/文件发送及 `get_file_url`。
- 用户 API：`get_user_info`。
- 超级群 API：群信息、成员列表、成员信息、管理员、成员数量、邀请链接。
- 超级群变更 API：置顶、取消置顶、取消全部置顶、设置标题、恢复标题、设置描述、恢复描述。
- 管理 API：针对非所有者的目标机器人禁言与解除禁言。
- 破坏性 API：踢出一次性目标机器人，再让测试机器人离开测试群。
- 观察到 `message.received`、`group.member_banned`、`group.member_left`、`bot.removed_from_group` 及 Telegram 专属会话成员更新的事件转换。

测试修复了一项真实兼容性问题：`unmute_member` 此前使用 Telegram 已移除的 `can_send_media_messages` 权限字段。
现在使用当前 `python-telegram-bot` 要求的拆分媒体权限字段。

## 独立 Runtime 插件 E2E 记录

2026 年 5 月 10 日使用 `EBAEventProbe`、SDK 独立运行时、Telegram Lite、`@rockchinq_bot` 及 `Rock'sBotGroup` 验证。

证据：

- 私聊 JSONL：`data/temp/telegram-plugin-e2e-rerun.jsonl`
- 群聊 JSONL：`data/temp/telegram-plugin-e2e-group.jsonl`
- 私聊媒体 JSONL：`data/temp/telegram-plugin-e2e-media-ui.jsonl`

观察并验证：

- `MessageReceived` 到达插件，包含 `bot_uuid=eba-telegram-live`、`adapter_name=telegram`、通用发送者/会话字段及通用 `MessageChain` 内容。
- 将机器人加入 `Rock'sBotGroup` 后，`BotInvitedToGroup` 到达插件。
- SDK API 调用成功：`get_langbot_version`、`get_bots`、`get_bot_info`、`send_message`、插件存储、Workspace 存储、`list_plugins_manifest`、`list_commands`、`list_tools` 及 `list_knowledge_bases`。
- 私聊与群聊出站组件扫描成功：纯文本、提及文本/等效内容、base64 图片、引用回复、文件/文档及扁平转发兜底。群聊模式还覆盖 `AtAll` 兜底行为。
- 通过插件路径验证真实 Telegram Lite 私聊入站媒体：发送的文档以通用 `File` 到达，发送的照片以通用 `Image` 到达。
- Telegram 平台 API 扫描对安全群操作成功：`get_chat_administrators`、`get_chat_member_count` 及 `send_chat_action`。
- 通用群/用户 API 在群聊模式成功：`get_user_info`、`get_group_info`、`get_group_member_list` 及 `get_group_member_info`。

本轮 E2E 已记录限制：

- 插件 E2E 证据中未完成真实 Telegram UI 入站语音、表情包/表情作为通用组件以及回复/引用消息。
- 此 Telegram 适配器不支持 `get_message`、`get_friend_list` 及 `get_group_list`。
- 置顶/取消置顶、标题/描述更改、创建邀请链接、管理、踢出及离开等改变状态/破坏性的 Telegram 专属操作未在插件运行中重复。仍属于可选加入的真实探测用例。
- 当前适配器中，Telegram 不为原生表情包/表情语义暴露可移植的通用 `Face` 组件。

## 对未来适配器的说明

Telegram 是以下方面的参考实现：

- 将平台专属操作保留在 `call_platform_api` 后面。
- 将不支持的通用 API 视为显式 `NotSupportedError`。
- 将破坏性真实测试操作通过 CLI 标记控制。
- 从真实探测输出中脱敏访问令牌。
