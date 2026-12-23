# LINE EBA 适配器

## 结构

LINE 按标准 EBA 适配器布局迁移至 `src/langbot/pkg/platform/adapters/line/`：

- `adapter.py` 负责生命周期、统一 Webhook 处理、签名验证、监听器分发及出站发送/回复。
- `event_converter.py` 将 LINE Webhook 事件映射为 `message.received`、`message.deleted`、群成员事件及 `platform.specific`。
- `message_converter.py` 将通用 `MessageChain` 组件映射为 LINE 消息对象，
  并将入站 LINE 文本/图像/语音载荷映射回 EBA 组件。
- `api_impl.py` 通过 LINE Messaging API 实现可选通用 API。
- `platform_api.py` 声明安全的 LINE 专用透传操作。
- `manifest.yaml` 声明 `line-omni`。

旧适配器 `src/langbot/pkg/platform/sources/line.py` 保持不变。

请求处理复用旧适配器已验证的行为：`WebhookParser` 校验 `X-Line-Signature`，
Webhook 立即确认接收，每个事件在后台任务中转换并分发。

## 配置

| 字段 | 必填 | 说明 |
|-------|----------|-------|
| `webhook_url` | 否 | 由 LangBot 生成。将其粘贴到 LINE Developers 控制台并开启“Use webhook”。 |
| `channel_access_token` | 是 | 长期频道访问令牌，用于所有出站调用。 |
| `channel_secret` | 是 | 频道密钥，用于校验 `X-Line-Signature`。 |

启动时通过 `get_bot_info` 解析 `bot_account_id`，以丢弃适配器自身消息。

## 事件

| 事件 | 说明 |
|-------|-------|
| `message.received` | 文本、图片、语音及其他消息类型。群组和聊天室映射为群聊身份。LINE 提及转换为 `At` 组件。 |
| `message.deleted` | LINE `unsend`（取消发送）事件产生该事件。 |
| `group.member_joined` | `memberJoined` 产生该事件；所列首位成员为事件主体。 |
| `group.member_left` | `memberLeft` 产生该事件。 |
| `bot.invited_to_group` | 官方账号加入群组或聊天室（`join`）时产生。 |
| `bot.removed_from_group` | 官方账号离开（`leave`）时产生。 |
| `platform.specific` | `line.follow`、`line.unfollow`、`line.postback`、`line.beacon` 及其他 LINE 事件类型，`data` 含 `chat_id`。 |

旧流水线绑定仍然接收 `FriendMessage` / `GroupMessage`；适配器为其转换统一事件。

## 通用 API

必需：

- `send_message`
- `reply_message`

可选：

- `get_user_info`
- `get_group_info`
- `leave_group`
- `call_platform_api`

`reply_message` 使用事件回复令牌，在令牌被拒绝或已使用时回退到 `push_message`，
确保多消息回复仍然能够送达。

## 平台 API

| 操作 | 说明 |
|--------|-------|
| `get_bot_info` | 返回官方账号资料。 |
| `get_profile` | 调用 `get_profile` 获取指定用户 ID 的资料。 |
| `get_group_summary` | 调用 `get_group_summary` 获取指定群组 ID 的概要。 |

## 已知限制

- LINE 没有群成员列表 API，因此 `get_group_member_list` 抛出 `NotSupportedError`。
- 出站图片需要公网 URL：Messaging API 获取 `originalContentUrl`，
  因此仅含 base64 的 `Image` 组件会抛出 `NotSupportedError`，而非静默不发送。
- LINE 没有消息编辑 API；`edit_message` 抛出 `NotSupportedError`。不支持流式输出。
- 每次调用最多五条消息，每条文本消息最多 5000 字符；较长消息链拆为多个请求。
- 离线覆盖位于 `tests/unit_tests/platform/test_line_eba_adapter.py`。
  真实频道（Webhook 投递、回复令牌、媒体下载）仍须通过真实 LINE 官方账号验证。

## 活动提示隔离（2026-12-03）

每条入站消息只发送一次 Push 提示，以保留回复令牌。
覆盖私聊/群组/聊天室、旧式/统一事件、并发提示及 Push 失败。

证据：`tests/unit_tests/platform/test_remaining_activity_delivery.py` 中 Linux 单元/传输测试，
包括 MessagePolicyRuntime 投递。此次变更未发送真实平台 UI 消息；独立 Plugin Runtime 验收仍未验证。
