# OneBot v11 / aiocqhttp EBA 适配器

## 状态

OneBot v11 已迁移至 EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/aiocqhttp/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
├── types.py
└── onebot.png
```

EBA 适配器注册为 `aiocqhttp-omni`。旧版适配器仍位于 `src/langbot/pkg/platform/sources/aiocqhttp.py`。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `host` | 是 | `0.0.0.0` | OneBot 端点连接的反向 WebSocket 服务器主机地址。 |
| `port` | 是 | `2280` | 反向 WebSocket 监听端口。 |
| `access-token` | 否 | `""` | OneBot 访问令牌（若端点配置使用令牌）。 |

## 事件

适配器声明以下 EBA 事件：

- `message.received`
- `message.deleted`
- `group.member_joined`
- `group.member_left`
- `group.member_banned`
- `friend.request_received`
- `friend.added`
- `bot.invited_to_group`
- `bot.removed_from_group`
- `bot.muted`
- `bot.unmuted`
- `platform.specific`

`platform.specific` 用于尚无通用 EBA 事件类型的 OneBot 通知/请求/元事件，
例如群管理员变更、群文件上传、戳一戳、荣誉变更和非机器人用户入群请求。

## 通用 API

| API | 状态 | 备注 |
|-----|--------|-------|
| `send_message` | 支持 | 支持私聊和群聊文本、提及、图片、语音、文件、表情及扁平化转发；群合并转发尽可能通过 OneBot 转发 API 发送。 |
| `reply_message` | 支持 | 使用原始 OneBot 事件，可在前面添加回复消息段。 |
| `edit_message` | 不支持 | OneBot v11 无标准消息编辑操作。 |
| `delete_message` | 支持 | 使用 `delete_msg`；权限取决于端点和群角色。 |
| `forward_message` | 支持 | 通过 `get_msg` 获取源消息并发送其内容到目标聊天，模拟转发。 |
| `get_message` | 支持 | 使用 `get_msg` 并将响应转换为 `MessageReceivedEvent`。 |
| `get_group_info` | 支持 | 使用 `get_group_info`。 |
| `get_group_list` | 支持 | 使用 `get_group_list`。 |
| `get_group_member_list` | 支持 | 使用 `get_group_member_list`。 |
| `get_group_member_info` | 支持 | 使用 `get_group_member_info`。 |
| `set_group_name` | 支持 | 使用 `set_group_name`；模拟端点可能不支持。 |
| `get_user_info` | 支持 | 使用 `get_stranger_info`。 |
| `get_friend_list` | 支持 | 使用 `get_friend_list`。 |
| `approve_friend_request` | 支持 | 使用 `set_friend_add_request`。 |
| `approve_group_invite` | 支持 | 使用 `set_group_add_request`，参数 `sub_type=invite`。 |
| `upload_file` | 不支持 | OneBot v11 有端点专属文件上传扩展，但无可移植独立上传操作。 |
| `get_file_url` | 不支持 | OneBot v11 文件 URL 解析依赖端点。可用时使用 `call_platform_api("get_image")`、`get_record` 或端点扩展。 |
| `mute_member` | 支持 | 使用 `set_group_ban`。 |
| `unmute_member` | 支持 | 使用 `set_group_ban`，持续时间为 `0`。 |
| `kick_member` | 支持 | 有破坏性；仅对一次性测试成员测试。 |
| `leave_group` | 支持 | 有破坏性；应在实时测试最后运行。 |
| `call_platform_api` | 支持 | 见下文。 |

## 平台专属 API

`call_platform_api(action, params)` 支持：

- `get_login_info`
- `get_status`
- `get_version_info`
- `get_group_honor_info`
- `set_group_card`
- `set_group_special_title`
- `set_group_admin`
- `set_group_whole_ban`
- `send_group_forward_msg`
- `get_forward_msg`
- `get_record`
- `get_image`
- `can_send_image`
- `can_send_record`

## 消息转换说明

入站 OneBot 消息段在 LangBot Core/插件分派前转换为通用 `MessageChain` 组件：

- `text` → `Plain`
- `at` → `At` / `AtAll`
- `image` → `Image`，或 OneBot 表情包图片的 `Face`
- `record` → `Voice`
- `file` → `File`
- `reply` → `Quote`
- `face`、`rps`、`dice` → `Face`
- 不支持的消息段 → `Unknown`

出站 `MessageChain` 组件转回 `aiocqhttp.Message` 消息段。
Base64 媒体字符串规范化为 OneBot 的 `base64://...` 格式。

## 实时测试记录

直接实时探针为：

```bash
PYTHONPATH=/path/to/LangBot/sdk/src \
uv run python tests/e2e/live_aiocqhttp_eba_probe.py --host 127.0.0.1 --port 2280
```

它直接启动反向 WebSocket 适配器，将观测到的 EBA 事件记录至
`data/temp/aiocqhttp_eba_live_probe.jsonl`，
等待真实 Matcha 或 OneBot 消息，随后在端点支持范围内尝试回复/发送/获取/删除/群组/用户/平台 API 调用。

2026 年 5 月 10 日，使用连接到 `ws://127.0.0.1:2280/ws` 的本地 Matcha 验证：

- 真实入站群消息转换为 `MessageReceivedEvent`。
- 真实生命周期连接转换为 `PlatformSpecificEvent`。
- 真实回复 API 成功，在 Matcha 中渲染带引用的机器人回复。
- 真实主动发送 API 成功，在 Matcha 中渲染机器人群消息。
- 真实出站组件遍历成功覆盖文本、`At`、`AtAll`、`Face` 和 base64 `Image`。
- 针对 Matcha 的真实 `get_message`、`get_group_info`、`get_login_info`、`get_status`、
  `get_version_info`、`can_send_image` 和 `can_send_record` 调用成功。
- 单元转换及 API 形状测试通过，覆盖 `Plain`、`At`、`AtAll`、`Image`、`Voice`、
  `File`、`Quote`、`Face`、`rps`、`dice`、`Forward`、`Unknown`、
  私聊/群聊消息事件、删除通知、群成员加入/离开/禁言通知、机器人禁言通知、
  好友申请、群邀请、好友添加通知、分派特异性、发送、回复、删除、转发、获取消息、群组 API、
  用户 API、请求批准 API、管理 API、退出群组、不支持的文件 API 及全部声明的 `call_platform_api` 操作。

跳过或剩余实时测试事项：

- `edit_message`：OneBot v11 无标准编辑操作，因此未实现。
- `upload_file` 和 `get_file_url`：未作为通用 API 实现，因为 OneBot v11 可移植文件上传/下载 URL 语义依赖端点。
- `kick_member` 和 `leave_group`：有破坏性；仅在显式 `--destructive` 参数及一次性 Matcha/OneBot 状态下运行。
- `group.info_updated`、消息反应及消息编辑未声明，因为 OneBot v11 未提供标准对应项。
- 本次运行中，Matcha 渲染出站 `File` 消息段时返回 `ActionFailed`，且不支持合并转发操作。
  适配器保留转换/API 实现，因为它们是有效的 OneBot/NapCat 风格能力，但 Matcha 实时探针将其记录为跳过。
- Matcha 为测试群返回空 `get_group_member_list`，因此此次运行中的 `get_group_member_info`、
  禁言/解除禁言、踢出及退出仅由单元/API 形状测试覆盖。

## 独立 Runtime 插件端到端测试记录

2026 年 5 月 10 日使用 `EBAEventProbe`、SDK 独立 Runtime、LangBot `--standalone-runtime`、
本地 Matcha 及群 `测试群` 验证。

证据：

- 插件 JSONL：`data/temp/aiocqhttp-plugin-e2e-20260510-multiformat.jsonl`

观测并验证：

- 真实 Matcha 群消息作为 `MessageReceived` 到达插件，带有 `bot_uuid=eba-aiocqhttp-matcha`、
  `adapter_name=aiocqhttp`、通用 `Source`/`Plain` 消息组件、通用发送者及通用群组标识。
- 协议层 OneBot 反向 WebSocket 事件以 `MessageReceived` 到达插件，包含混合通用消息链：
  `Source`、`Plain`、`At`、`Face`、`Image`、`Voice`、`File`、`Quote` 以及尾部 `Plain`。
  这证明混合入站 OneBot 载荷经过真实适配器 + LangBot + 独立 Runtime + 插件的路径，
  但并非由 Matcha UI 发送。
- SDK API 调用成功：`get_langbot_version`、`get_bots`、`get_bot_info`、`send_message`、
  插件存储、Workspace 存储、`list_plugins_manifest`、`list_commands`、`list_tools` 和 `list_knowledge_bases`。
- 出站组件遍历成功：纯文本加 `At`/`Face`、`AtAll`、base64 `Image` 和引用回复。
- 通用 API 经插件路径调用成功：`get_message`、`get_user_info`、`get_friend_list`、
  `get_group_info`、`get_group_list`、`get_group_member_list` 和 `get_group_member_info`。
- 安全 OneBot 平台 API 经 `call_platform_api` 调用成功：`get_login_info`、`get_status`、
  `get_version_info`、`can_send_image` 和 `can_send_record`。

本次端到端运行记录的 Matcha 限制：

- Matcha UI 未提供完整的入站图片/文件上传/发送路径。
  丰富的入站媒体证据是 `plugin-e2e-protocol`，而非 UI 层媒体上传证据。
- 即使适配器发出官方 `file` 消息段形状，出站 `File` 在 Matcha 中仍失败。
- 出站 `Forward` 失败，因为 Matcha 对合并转发返回不支持的操作。
- `get_group_honor_info` 失败，因为 Matcha 返回不支持的操作。
- 无一次性夹具时，未运行有破坏性/管理类 API，例如禁言、解除禁言、踢出、退出、群重命名、
  群名片/头衔/管理员/全员禁言变更以及请求批准。
