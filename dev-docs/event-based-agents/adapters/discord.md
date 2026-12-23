# Discord EBA 适配器

## 状态

Discord 已从旧版源适配器迁移：

```text
src/langbot/pkg/platform/sources/discord.py
src/langbot/pkg/platform/sources/discord.yaml
```

EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/discord/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
├── types.py
└── voice.py
```

适配器注册为 `discord-omni`。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `client_id` | 是 | `""` | Discord 应用客户端 ID。 |
| `token` | 是 | `""` | Discord 机器人令牌。 |

机器人需要目标测试服务器的网关权限及 Intent。消息正文需要 Message Content Intent，
成员 API/事件需要 Server Members Intent，反应事件需要 Reactions Intent 及频道权限。

## 事件

Discord 声明以下 EBA 事件：

- `message.received`
- `message.edited`
- `message.deleted`
- `message.reaction`
- `group.member_joined`
- `group.member_left`
- `bot.invited_to_group`
- `bot.removed_from_group`
- `platform.specific`

无法明确映射到通用事件的 Discord 专属事件应以 `platform.specific` 提供。

## 通用 API

| API | 状态 | 备注 |
|-----|-----------------|-------|
| `send_message` | 支持 | 通过 Discord 消息和附件支持文本、图片、文件和混合消息链。 |
| `reply_message` | 支持 | 回复已接收的 EBA 消息事件时使用 Discord 消息引用。 |
| `edit_message` | 支持 | 机器人可编辑自身消息。文件编辑通过清除旧附件并按需发送替换文件实现。 |
| `delete_message` | 支持 | 删除非机器人消息需要消息管理权限。 |
| `forward_message` | 模拟 | Discord 无原生转发 API；适配器复制内容及附件。 |
| `get_group_info` | 支持 | 将 Discord 服务器元数据映射至 EBA 群组信息。 |
| `get_group_member_list` | 支持 | 需要成员缓存或 Server Members Intent/获取权限。 |
| `get_group_member_info` | 支持 | 将 Discord 角色/权限映射至 EBA 成员角色。 |
| `get_user_info` | 支持 | 使用 Discord 用户获取/缓存。 |
| `upload_file` | 不支持 | Discord 将文件作为消息附件上传；独立上传抛出 `NotSupportedError`。 |
| `get_file_url` | 支持 | Discord 附件 URL 已可下载，因此适配器返回输入 URL。 |
| `mute_member` | 尽可能支持 | 使用 Discord timeout API，需要服务器管理权限。 |
| `unmute_member` | 尽可能支持 | 清除 timeout，需要服务器管理权限。 |
| `kick_member` | 支持 | 有破坏性；仅对一次性测试账户/机器人测试。 |
| `leave_group` | 支持 | 机器人退出服务器；有破坏性，应最后执行。 |
| `call_platform_api` | 支持 | Discord 专属操作位于此处。 |

## 平台专属 API

`call_platform_api(action, params)` 支持：

- `get_channel`
- `get_guild`
- `get_guild_channels`
- `get_guild_roles`
- `create_invite`
- `pin_message`
- `unpin_message`
- `add_reaction`
- `remove_reaction`
- `typing`

语音辅助功能特意保留为 Discord 专属功能：

- `join_voice_channel`
- `leave_voice_channel`
- `get_voice_connection_status`
- `list_active_voice_connections`
- `get_voice_channel_info`

## 实时测试记录

实时探针为：

```bash
uv run python tests/e2e/live_discord_eba_probe.py --help
```

2026 年 5 月 7 日使用新建的 Discord 应用/机器人 `LangBot EBA Test 0507`、LangBot Discord 服务器及
`#🐞-debugging` 频道验证：

- SDK 独立 Runtime 启用了 WebSocket 控制/调试端口，`EBAEventProbe` 插件通过 `lbp run` 连接。
- Plugin Runtime 通过 LangBot 接收到真实 Discord 事件：`BotInvitedToGroup`、`MessageReceived`、`MessageReactionReceived` 添加/删除、`MessageEdited` 和 `MessageDeleted`。
- Plugin Runtime API 调用通过独立 Runtime 成功：`get_langbot_version`、`get_bots`、`get_bot_info`、`send_message`、插件存储 API、Workspace 存储 API、`list_plugins_manifest`、`list_commands`、`list_tools` 和 `list_knowledge_bases`。
- 直接实时适配器探针观测到 `message.received`、`message.edited`、`message.deleted` 和 `bot.removed_from_group`。
- 验证消息 API：发送、回复、编辑、删除、转发、文本/图片/文件混合消息链。
- 验证用户及服务器 API：`get_user_info`、`get_group_info`、`get_group_member_list`、`get_group_member_info`。
- 验证平台专属 API：`get_channel`、`get_guild`、`get_guild_channels`、`get_guild_roles`、`create_invite`、`typing`、`pin_message`、`unpin_message`、`add_reaction`、`remove_reaction`。
- 验证不支持 API 的行为：`upload_file` 抛出 `NotSupportedError`。
- 最后验证有破坏性的 API：`leave_group`，发出 `bot.removed_from_group`。

共享 LangBot 服务器实时运行未验证 `mute_member`、`unmute_member` 和 `kick_member`，
因为运行未使用一次性测试目标成员。它们通过 Discord timeout/kick API 实现，
仅应对一次性测试账户或机器人使用。

测试修复了一个实际测试夹具问题：`EBAEventProbe` 之前假定 `get_bots()` 返回 UUID 字符串。
当前独立 Runtime 返回机器人字典，因此探针现选择已启用的机器人字典，
并将其 `uuid` 传给 `get_bot_info` 和 `send_message`。
探针现亦订阅 `MessageDeleted`。

## 独立 Runtime 插件端到端测试记录

2026 年 5 月 10 日再次使用 SDK 独立 Runtime、LangBot `--standalone-runtime`、
Discord 网页客户端、LangBot 服务器和 `#🐞-debugging` 验证。

证据：

- 主插件 JSONL：`data/temp/discord-plugin-e2e-20260510-final.jsonl`
- LangBot Runtime 日志：`data/temp/discord-langbot-e2e-20260510-rerun.log`

观测并验证：

- 新邀请的 Discord 机器人连接到 LangBot 服务器，在 `#🐞-debugging` 接收真实网页客户端消息。
- `MessageReceived` 到达插件，具有 `bot_uuid=eba-discord-live`、`adapter_name=discord`、
  通用 `Source`/`Plain` 消息组件、通用 `User` 及用于服务器的通用 `UserGroup`。
- SDK API 调用成功：`get_langbot_version`、`get_bots`、`get_bot_info`、`send_message`、
  插件存储、Workspace 存储、`list_plugins_manifest`、`list_commands`、`list_tools` 和 `list_knowledge_bases`。
- 出站组件遍历成功：纯文本加用户提及、`AtAll`/`@everyone`、base64 图片、引用回复、文件附件和扁平化转发回退。
- 通用 API 成功：`get_user_info`、`get_group_info`、`get_group_member_list` 和 `get_group_member_info`。
- Discord 平台 API 通过 `call_platform_api` 调用成功：`get_channel`、`typing`、`get_guild`、`get_guild_channels` 和 `get_guild_roles`。

本次端到端运行记录的限制：

- 插件 E2E 证据未完成真实 Discord 界面的入站附件/图片/文件、回复/引用及新提及链消息。
  机器人的出站图片/文件附件不能证明入站附件转换。
- 5 月 10 日稍后的 UI 重试可以在 Discord 消息框写入文本，但客户端发送按钮始终禁用，未发送消息，因此未产生新的插件证据。
- 此 Discord 适配器不支持 `get_message`、`get_friend_list` 和 `get_group_list`。
- 未在共享 LangBot 服务器上重复执行有破坏性的管理和退出服务器 API。
- 原生 Discord 语音不表示为通用 `Voice`；类似音频的载荷视为文件附件。
- 超出 Discord 2000 字符上限的出站文本在 `send_message`、`reply_message`、恢复回复、交互后续回复、`edit_message`、`forward_message` 和流式传输中拆分（`message_split.py`）：先按换行，再按空白字符，关闭/重新打开代码围栏；回复引用置于第一条消息，文件置于最后一条。`MessageResult.message_id` 为第一条消息；`raw.message_ids` 列出全部消息 ID。
- `create_invite`、置顶/取消置顶及反应变更由之前的直接实时探针覆盖；最终插件运行未重复，以避免额外共享服务器副作用。
