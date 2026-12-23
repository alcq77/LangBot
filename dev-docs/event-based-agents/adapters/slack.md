# Slack EBA 适配器

## 结构

Slack 迁移至 `src/langbot/pkg/platform/adapters/slack/`，采用标准 EBA 适配器结构：

- `adapter.py` 负责生命周期、监听器分发、统一 Webhook 处理、出站发送/回复及事件缓存。
- `event_converter.py` 将 Slack `im`、`app_mention` 及符合条件的频道线程回复映射为 `message.received`。
- `message_converter.py` 映射文本组件及入站附件；`libs/slack_api/media.py` 发送消息链、上传媒体并应用 `Quote` 线程引用。
- `api_impl.py` 提供基于缓存的通用读取 API。
- `platform_api.py` 声明安全的 Slack 专属 API 操作。
- `manifest.yaml` 声明 `slack-omni`。

旧版 `src/langbot/pkg/platform/sources/slack.py` 适配器保持不变。

## 配置

| 字段 | 必填 | 说明 |
|-------|----------|-------|
| `webhook_url` | 否 | 由 LangBot 生成。粘贴到 Slack Event Subscriptions。 |
| `bot_token` | 是 | Slack 机器人令牌，通常是 `xoxb-...`。 |
| `signing_secret` | 是 | Slack 应用签名密钥。 |

## 事件

| 事件 | 说明 |
|-------|-------|
| `message.received` | 私聊 `im` 消息、频道 `app_mention` 事件及机器人发起的线程中未提及机器人的回复均触发此事件。频道消息映射为群聊。 |
| `platform.specific` | 保留给未转换为通用消息事件的 Slack 事件类型。 |

## 通用 API

必需：

- `send_message`
- `reply_message`

可选：

- `get_message`
- `get_user_info`
- `get_friend_list`
- `get_group_info`
- `get_group_list`
- `get_group_member_list`
- `get_group_member_info`
- `call_platform_api`

基于缓存的 API 仅在观察到相关入站事件后可用。

### 回复与线程

- 对于私信和频道消息，`MessageReceivedEvent.thread_id` 在存在 Slack `thread_ts` 时以字符串形式携带该值。没有 `thread_ts` 时，即使消息存在 `ts`，该字段默认也是 `None`。
- `send_message` 将第一个响应的 Slack 消息 `ts` 作为 `MessageResult.message_id` 返回；没有消息时间戳的响应（如纯文件上传）使其保持为空。
- 含 `Quote(id=ts, origin=MessageChain([]))` 的出站消息链通过标准消息 API 发送到该线程。不需要 Slack 专属操作。
- 入站频道线程回复以 `Quote(id=thread_ts, origin=MessageChain([]))` 结尾，引用线程根消息而非某条回复。
- 机器人发起的线程中的回复即便未 @机器人也会分发。这些回复不会获取合成的 `At`，因此流水线提及规则仍区分提及与普通线程回复。
- 除 `app_mention` 和应用使用的私信事件之外，还要订阅公开频道消息的 `message.channels` 及私有频道消息的 `message.groups`。没有频道消息订阅时，未提及机器人的回复不会到达适配器。
- `reply_message` 保持在来源线程内；`quote_origin=True` 会从尚未形成线程的源消息新建线程。

## 平台 API

| 操作 | 说明 |
|--------|-------|
| `get_mode` | 返回 Webhook 模式及配置的机器人账户 ID。 |
| `auth_test` | 使用已配置的机器人令牌调用 Slack `auth.test`。 |

## 已知限制

- 文件、图片及语音上传使用 `files_upload_v2`；每个组件的附件字节限制为 20 MiB。
- 机器人发起线程以外且没有提及机器人的频道消息被忽略。线程分发要求载荷的 `parent_user_id` 匹配已知机器人用户 ID。
- 真实在线测试需要在 Slack Event Subscriptions 中配置公网回调 URL。

## 验证

本地模拟单元覆盖验证 manifest 一致性、事件转换、旧版监听器兼容性、基于缓存的 API、发送/回复路由及声明的平台 API。

2026 年 6 月 2 日，相对于 `dev.rockchin.top`，使用 Slack 私信输入并通过独立运行时运行 `EBAEventProbe`，收集了插件 E2E 证据。

证据文件：`/home/wgc/LangBotxg/LangBotEbaTest/data/temp/slack_eba_plugin_probe.jsonl`。

观察结果：

- 真实 Slack 私聊文本产生 `MessageReceived`，包含 `adapter_name=slack-omni`、`Source + Plain`、私聊类型及已填充的 `bot_uuid`。
- 安全通用 API 通过：`get_message`、`get_user_info`、`get_friend_list`。
- 出站组件兜底扫描通过 `send_message`：纯文本/at/表情、图片、引用、文件及转发。
- 声明的 Slack 平台 API 通过：`get_mode`、`auth_test`。

尚待完成：

- 频道 `app_mention` 插件 E2E。
- 真实入站 Slack 文件/图片 UI 证据。

真实探测脚手架：`tests/e2e/live_slack_eba_probe.py`。
