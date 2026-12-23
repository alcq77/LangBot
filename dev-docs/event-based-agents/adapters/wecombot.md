# 企业微信智能机器人 EBA 适配器

## 状态

企业微信智能机器人现具有 EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/wecombot/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
└── types.py
```

适配器注册为 `wecombot-omni`。

它与常规企业微信内部应用（`wecom-omni`）独立。
WeComBot 支持 WebSocket 长连接模式，该模式不需要 Webhook URL。
当 `enable-webhook=true` 时仍可使用 Webhook 模式。

## AI 交互

WebSocket 模式下，`interaction.request` 将操作渲染为 `button_interaction` 模板卡片。
单个 `select` 字段渲染为原生 `multiple_interaction` 下拉框，带提交按钮（最多 10 个选项）。
根据企业微信智能机器人事件协议文档，回调的
`selected_items.selected_item[].option_ids.option_id` 携带所选选项 ID。
Host 从持久化交互请求解析原始选项值。
Webhook 模式不提供此主动卡片 API。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `BotId` | WebSocket 模式为是 | `""` | 企业微信智能机器人 ID。 |
| `robot_name` | 是 | `""` | 机器人显示名称，用于去除入站群消息文本中的机器人提及。 |
| `enable-webhook` | 是 | `false` | `false` 使用 WebSocket 长连接模式；`true` 使用 Webhook 回调模式。 |
| `webhook_url` | 否 | `""` | 统一 Webhook URL，仅在启用 Webhook 模式时需要。 |
| `Secret` | WebSocket 模式为是 | `""` | 长连接模式的企业微信智能机器人密钥。 |
| `Corpid` | Webhook 模式为是 | `""` | Webhook 回调模式的企业微信企业 ID。 |
| `Token` | Webhook 模式为是 | `""` | 企业微信回调令牌。 |
| `EncodingAESKey` | Webhook 模式为是；WebSocket 媒体解密可选 | `""` | 消息加解密密钥。 |
| `enable-stream-reply` | 否 | `true` | 启用 WeComBot 流式回复。 |

## 事件

WeComBot 声明以下 EBA 事件：

- `message.received`
- `feedback.received`
- `platform.specific`

`message.received` 覆盖 WeComBot SDK 的私聊和群聊消息。
`feedback.received` 覆盖 WeComBot 点赞/点踩反馈回调。
没有通用 EBA 对应项的原生 SDK 事件作为 `platform.specific` 发出。

## 通用 API

| API | 状态 | 备注 |
|-----|--------|-------|
| `send_message` | WebSocket 模式支持 | 主动向个人或群聊 ID 发送 Markdown/文本。Webhook 模式抛出 `NotSupportedError`，因为此处平台回调流程没有主动发送路径。 |
| `reply_message` | 支持 | WebSocket 模式通过原生 `req_id` 回复；Webhook 模式通过流终结/缓存回复。 |
| `get_message` | 支持从缓存获取 | 根据消息 ID 返回缓存的入站 `MessageReceivedEvent`。 |
| `get_user_info` | 支持从缓存获取 | WeComBot 事件携带用户资料；未声明完整用户查询端点。 |
| `get_friend_list` | 部分支持 | 返回此适配器实例观测到的用户。 |
| `get_group_info` | 支持从缓存获取 | 返回从入站群聊消息观测到的群组。 |
| `get_group_member_info` | 支持从缓存获取 | 返回观测到的发送者/群成员对。 |
| `get_group_member_list` | 部分支持 | 仅返回缓存群组的已观测成员。 |
| `call_platform_api` | 支持 | 见下文。 |
| `edit_message` / `delete_message` / `forward_message` | 不支持 | 当前 SDK 封装中 WeComBot 不提供这些操作的可移植通用 API。 |
| `upload_file` / `get_file_url` | 不作为通用 API 支持 | 媒体在消息内表示；未声明可移植独立文件上传/URL API。 |
| 管理 / 退出 API | 不支持 | WeComBot 不通过此适配器提供相应通用管理操作。 |

## 平台专属 API

`call_platform_api(action, params)` 支持：

- `is_websocket_mode`
- `get_stream_session_status`
- `send_markdown`

`send_markdown` 仅在 WebSocket 模式可用。

## 单元验证

覆盖方式：

```bash
PYTHONPATH=/path/to/LangBot/sdk/src uv run pytest tests/unit_tests/platform/test_wecombot_eba_adapter.py
```

单元测试覆盖：

- Manifest 事件/API/平台操作与适配器声明匹配。
- 出站通用组件扁平化为 WeComBot Markdown/文本。
- 私聊及群聊原生事件转为 `MessageReceivedEvent`。
- 入站图片、文件、语音和引用组件映射至通用 `MessageChain`。
- 旧版 `FriendMessage`/`GroupMessage` 兼容性。
- EBA 监听器分派、消息/用户/群组/成员缓存、回复、发送、流式分块、反馈以及平台 API 调用。

## 实时探针

直接适配器探针为：

```bash
PYTHONPATH=/absolute/path/to/LangBot/sdk/src uv run python tests/e2e/live_wecombot_eba_probe.py --help
```

默认模式是 WebSocket 长连接，需要：

- `WECOMBOT_BOT_ID`
- `WECOMBOT_SECRET`
- `WECOMBOT_ROBOT_NAME`
- 可选 `WECOMBOT_ENCODING_AES_KEY`

Webhook 模式使用 `--webhook`，需要：

- `WECOMBOT_TOKEN`
- `WECOMBOT_ENCODING_AES_KEY`
- `WECOMBOT_CORPID`

探针将 JSONL 证据写入 `data/temp/wecombot_eba_live_probe.jsonl`，
等待真实 WeComBot 消息，记录通用 EBA 事件字段和消息组件，
随后运行安全的缓存/通用/平台 API 检查。

## 独立 Runtime 插件端到端测试记录

2026 年 5 月 27 日，使用 `EBAEventProbe`、SDK 独立 Runtime、LangBot Core
以及真实企业微信桌面客户端，在企业微信智能机器人私聊中验证。

证据：

- JSONL：`data/temp/wecombot_eba_plugin_probe.jsonl`
- Bot UUID：`9f5d4125-7b6d-4c98-8ca2-111111111111`
- 适配器：`wecombot-omni`
- 客户端：真实企业微信桌面客户端，私聊 `LangBot` BOT
- 模式：WebSocket 长连接（`enable-webhook=false`）

观测并验证：

- 真实用户侧消息作为 `MessageReceived` 到达插件，包含 `adapter_name=wecombot-omni`、
  通用发送者/聊天字段以及 `Source + Plain`。
- SDK API 经独立 Runtime 调用成功：`get_langbot_version`、`get_bots`、`get_bot_info`、`send_message`、
  插件/Workspace 存储、Manifest/列表 API 以及安全的缓存通用平台 API。
- 出站组件遍历在企业微信客户端可见，返回 `errcode=0`：
  纯文本/提及/表情回退、base64 图片标记、引用回退、文件标记及扁平化转发回退。
- 声明的 WeComBot 平台 API 通过 `plugin.call_platform_api` 调用成功：
  `is_websocket_mode`、`get_stream_session_status` 和 `send_markdown`。
- `send_markdown` 平台 API 在企业微信客户端产生可见机器人输出。

未完成：

- 点击可见的企业微信 AI 反馈按钮在此次运行中未产生 `FeedbackReceived` JSONL 条目，
  因此 `feedback.received` 在插件端到端层面仍未验证。
- 群聊入站及群组缓存/成员覆盖仍需真实群侧触发。
- 未覆盖企业微信客户端真实入站图片/文件/语音。

## 当前验收

当前状态为 **EBA 部分验收**。

阻塞或受限项：

- `feedback.received` 已实现并由单元测试覆盖，但未从桌面客户端点击观测到真实插件端到端反馈证据。
- 此处使用的 WeComBot SDK 回复/主动发送路径面向 Markdown/文本，
  因此出站图片/语音/文件扁平化为文本标记。
- 群成员 API 由缓存支持，只知晓在收到消息中观测到的成员。
- 未声明破坏性或管理 API，因为当前 WeComBot 协议接口不提供安全的通用对应操作。

## 聊天活动进度

`reply_progress` 委托给 `reply_message_chunk`，参数为 `is_final=False`，
保留待处理流以用于后续工具、检索及答案输出。
机器人消息策略提供引用选项。覆盖：`tests/unit_tests/test_pipeline_activity.py`
使用模拟分块发送器测试此适配器边界。
此变更的真实企业微信界面及独立 Runtime 活动通知验收仍未验证。

## 活动隔离（2026-12-03）

已有进度钩子在 WebSocket 和 Webhook 模式下得到验证。
进度不会终结流或调用最终回复路径。记录的 WebSocket 帧显示由最终答案替换。

证据：`tests/unit_tests/platform/test_remaining_activity_delivery.py` 中的 Linux 单元/传输测试，
包括 MessagePolicyRuntime 投递。此变更未发送真实平台界面消息；
独立 Plugin Runtime 验收仍未验证。
