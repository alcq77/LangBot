# EBA 适配器验收检查清单

此清单是每个 Event-Based Agents 平台适配器的架构级验收标准，不针对特定平台。
适配器必须具备对照此清单的书面结果，才能完成迁移。

## 证据等级

在适配器记录中一致使用以下证据等级：

| 等级 | 含义 | 能否标记完成 |
|-------|---------|-------------------|
| `plugin-e2e-ui` | 真实 SDK 插件通过独立 Runtime、LangBot Core、已迁移适配器，以及真实平台/模拟器 UI 操作运行。 | 可以 |
| `plugin-e2e-protocol` | 真实 SDK 插件通过独立 Runtime、LangBot Core 和已迁移适配器运行，事件从协议边界注入，例如 OneBot 反向 WebSocket 事件。 | 部分；不得声称为 UI 覆盖 |
| `plugin-e2e-outbound` | 真实 SDK 插件调用 API，机器人输出在真实平台/模拟器 UI 中可见。 | 仅发送/API 覆盖可标记完成 |
| `adapter-live` | 直接适配器探针连接真实或模拟平台端点，绕过 Plugin Runtime。 | 不可以，仅辅助 |
| `unit` | 使用模拟平台 SDK 对象或模拟 API 的单元/API 形状测试。 | 不可以，仅辅助 |
| `not-supported` | 平台协议或 SDK 无对应能力。必须包含原因和来源。 | 可以，明确标记不支持 |
| `blocked` | 因凭据、权限、端点缺口或模拟器缺口无法验证预期能力。 | 不可以 |

入站 UI 触发行为的主要验收路径必须为 `plugin-e2e-ui`，
机器人发送/API 行为必须为 `plugin-e2e-outbound`。
`adapter-live`、`plugin-e2e-protocol` 和 `unit` 测试有用，但必须准确标注。

## 必需架构路径

每个适配器必须证明此完整路径：

```text
Real platform / simulator UI
  -> platform SDK native event
  -> adapter event converter
  -> unified EBA event/entity/message types
  -> LangBot core event dispatch
  -> standalone SDK runtime
  -> real test plugin listener
  -> plugin calls platform APIs through SDK
  -> LangBot core API dispatch
  -> adapter API implementation
  -> real platform / simulator UI
```

测试插件必须记录包含如下内容的 JSONL 证据：

- 事件类及 `event.type`。
- 插件收到的 `bot_uuid` 和 `adapter_name`。
- 适配器名称。
- 聊天类型及聊天 ID。
- 发送者/用户/群组 ID，秘密已脱敏。
- 接收消息的消息组件列表。
- API 操作名称、输入摘要、结果或错误。
- 跳过某项时原始的不支持/阻塞原因。

## 必需消息接收测试

对于每个适配器，平台能接收的每种组件均必须通过 `plugin-e2e-ui` 测试入站消息转换。
若使用协议层注入，则标记为 `plugin-e2e-protocol`；
它证明适配器/Core/插件路径，但不能证明面向用户的平台 UI 可发送该组件。
若平台 UI/模拟器无法创建某组件，记录为 `blocked` 并说明端点限制。

| 组件 | 必需接收断言 |
|-----------|----------------------------|
| `Source` | 存在消息 ID 和时间戳，稳定程度满足回复/获取/删除 API。 |
| `Plain` | 文本精确保留，包括空格和多行内容。 |
| `At` | 被提及用户 ID 转换为通用 `At.target`。 |
| `AtAll` | 若平台支持，广播提及转换为通用 `AtAll`。 |
| `Image` | 表示图片 ID、URL、路径或 base64，不泄漏平台原生消息段形状。 |
| `Voice` | 当平台暴露语音/音频组件时，将其表示为 `Voice`。 |
| `File` | 可用时将文件名称、ID/URL 及大小表示为 `File`。 |
| `Quote` | 当平台暴露时，表示回复/引用来源 ID 及原始内容。 |
| `Face` | 原生表情/贴纸/骰子/猜拳类组件表示为 `Face`，或记录为平台专属。 |
| `Forward` | 当平台暴露结构化内容时，将合并/转发消息表示为 `Forward`。 |
| `Unknown` | 不支持的原生消息段转换为 `Unknown` 或 `PlatformSpecificEvent` 数据，而非崩溃。 |
| 混合链 | 含多种组件类型的消息保持顺序。 |

插件必须订阅 `MessageReceivedEvent` 并断言 `message_chain` 包含通用
`langbot_plugin.api.entities.builtin.platform.message` 组件，而非平台原生 SDK 对象。

## 必需消息发送测试

对于每个适配器，必须通过 `plugin-e2e-outbound` 测试出站消息转换：
由插件调用 SDK 平台 API，并验证平台 UI/模拟器收到预期消息。

| 组件 | 必需发送断言 |
|-----------|-------------------------|
| `Plain` | 文本在平台准确显示。 |
| `At` | 用户提及渲染为提及或平台对应表现。 |
| `AtAll` | 广播提及可渲染或明确不支持。 |
| `Image` | URL、路径或 base64 图片正确发送及渲染/下载。 |
| `Voice` | 支持时发送语音/音频。 |
| `File` | 支持时发送带名称及内容/链接的文件。 |
| `Quote` | 支持时，引用回复指向原始消息。 |
| `Face` | 发送原生表情/贴纸/骰子/猜拳，或明确不支持。 |
| `Forward` | 支持时发送转发/合并转发，否则记录回退行为。 |
| 混合链 | 在平台允许范围内尽可能保留组件顺序。 |

若平台仅在一个方向支持某种组件，适配器记录必须明确说明。

## 必需事件测试

插件必须订阅 `manifest.yaml -> spec.supported_events` 中声明的每个事件，
并记录 `plugin-e2e-ui`、`plugin-e2e-protocol`、`not-supported` 或 `blocked` 之一。

| 事件 | 必需断言 |
|-------|--------------------|
| `message.received` | 真实消息作为 `MessageReceivedEvent` 到达插件。 |
| `message.edited` | 若声明，编辑后的消息携带消息 ID 及新内容到达插件。 |
| `message.deleted` | 若声明，删除/撤回消息携带消息 ID 和可用的操作人到达插件。 |
| `message.reaction` | 若声明，反应添加/移除携带消息 ID、用户、反应及方向到达插件。 |
| `feedback.received` | 若声明，反馈载荷携带反馈类型及消息/会话 ID 到达插件。 |
| `group.member_joined` | 加入事件携带群组及成员到达插件。 |
| `group.member_left` | 离开/踢出事件携带群组、成员及踢出标记到达插件。 |
| `group.member_banned` | 禁言/封禁事件携带群组、成员、操作人及持续时间到达插件。 |
| `group.info_updated` | 若声明，群组元数据更新携带变更字段到达插件。 |
| `friend.request_received` | 好友申请携带请求 ID 和消息到达插件。 |
| `friend.added` | 好友添加事件到达插件。 |
| `friend.removed` | 若声明，好友移除事件到达插件。 |
| `bot.invited_to_group` | 机器人邀请/加入请求携带群组及邀请人/请求 ID 到达插件。 |
| `bot.removed_from_group` | 机器人移除事件携带群组及可用的操作人到达插件。 |
| `bot.muted` | 机器人禁言携带持续时间到达插件。 |
| `bot.unmuted` | 机器人解除禁言事件到达插件。 |
| `platform.specific` | 若声明，至少一个未映射的原生事件作为结构化平台专属数据投递。 |

除非已有实现路径及验收条目，否则不得在 Manifest 中声明事件。

## 必需通用 API 测试

插件必须调用 `manifest.yaml -> spec.supported_apis.required` 和 `optional` 中声明的每个通用 API。
每次调用均须记录输入摘要及结果。

| API | 必需断言 |
|-----|--------------------|
| `send_message` | 支持时，插件发送至私聊和群聊/频道目标。 |
| `reply_message` | 插件回复触发消息；支持时测试引用模式。 |
| `edit_message` | 若声明，插件编辑机器人发送的消息。 |
| `delete_message` | 若声明且权限允许，插件删除/撤回机器人发送的消息。 |
| `forward_message` | 若声明，插件转发或模拟转发真实消息。 |
| `get_message` | 插件获取真实消息并收到通用 `MessageReceivedEvent` 形状。 |
| `get_group_info` | 插件接收带 ID/名称/可用成员数的 `UserGroup`。 |
| `get_group_list` | 支持时，插件接收已加入群组/频道列表。 |
| `get_group_member_list` | 支持时，插件接收 `UserGroupMember` 列表。 |
| `get_group_member_info` | 插件接收单个成员，包含可用角色/显示名称。 |
| `set_group_name` | 若声明，插件变更并恢复一次性测试群组名称。 |
| `mute_member` | 若声明，插件禁言一次性测试目标。 |
| `unmute_member` | 若声明，插件解除同一目标禁言。 |
| `kick_member` | 若声明，仅在破坏性测试模式下踢出一次性测试目标。 |
| `leave_group` | 若声明，仅在破坏性测试模式且最后一步退出。 |
| `get_user_info` | 插件接收通用 `User` 形状。 |
| `get_friend_list` | 支持时，插件接收好友/联系人列表。 |
| `approve_friend_request` | 若声明，插件接受/拒绝一次性测试好友申请。 |
| `approve_group_invite` | 若声明，插件接受/拒绝一次性测试群邀请。 |
| `upload_file` | 若声明，插件上传一个真实小文件。 |
| `get_file_url` | 若声明，插件将真实文件 ID 解析为 URL。 |
| `call_platform_api` | 插件使用安全参数调用每个声明的平台专属操作。 |

破坏性 API 必须显式选择加入，并记录使用的准确目标。

SDK 必须暴露插件侧平台 API 的扩展入口以执行适配器专属操作。
验收插件应从接收真实平台事件的同一 EBA 事件处理函数调用，
从而使证据证明双向路径：

```text
plugin -> SDK call_platform_api -> LangBot core -> adapter call_platform_api -> platform SDK/API
```

结果返回 Plugin Runtime 前必须序列化为 JSON 安全值。

## 平台专属 API 测试

`manifest.yaml -> spec.platform_specific_apis` 中列出的每个操作均必须有一个验收条目：

- `plugin-e2e-ui` 或 `plugin-e2e-outbound`：由插件针对实时/模拟器端点调用。
- `plugin-e2e-protocol`：由插件在协议边界注入事件后调用；
  对端点专属模拟器有用，但必须标记。
- `not-supported`：从 Manifest 移除，或者在平台 SDK 暴露但此适配器有意不支持时说明原因。
- `blocked`：端点未实现、缺少权限或无安全夹具。

不得在 Manifest 保留无对应测试记录的平台专属 API。

## 必需兼容性测试

每个已迁移适配器还必须证明：

- Manifest 支持事件与 `adapter.get_supported_events()` 匹配。
- Manifest 支持 API 与 `adapter.get_supported_apis()` 匹配。
- Manifest 平台专属操作与 `PLATFORM_API_MAP` 匹配。
- Core 注册旧版 `FriendMessage` / `GroupMessage` 监听器时，仍可正常工作。
- EBA 监听器分派优先最具体事件类，其次 `EBAEvent`，再次基类 `Event`。
- 自身消息过滤防止机器人回显循环，同时不丢弃 API 测试所需编辑/删除/管理事件。
- `source_platform_object` 存在供回复/调试，但插件通用行为不需要它。

## 每个适配器的必需文档

每个适配器文档必须包含：

- 适配器目录及 Manifest 名称
- 配置表
- 各事件附证据等级的支持事件表
- 各 API 附证据等级的支持通用 API 表
- 各操作附证据等级的平台专属 API 表
- 各组件附证据等级的接收组件表
- 各组件附证据等级的发送组件表
- 准确测试日期
- 使用的准确平台端点或模拟器
- 独立 Runtime 命令
- 测试使用的插件路径/名称
- 证据 JSONL 路径
- 已执行或明确跳过的破坏性操作
- 阻塞项及原因

## 验收规则

仅在以下条件满足时，适配器可标记为已迁移：

1. 全部声明事件均有 `plugin-e2e-ui`、有充分理由的 `plugin-e2e-protocol` 或 `not-supported` 证据。
2. 全部声明 API 均有 `plugin-e2e-outbound` 或 `not-supported` 证据。
3. 全部平台支持的接收组件均有 `plugin-e2e-ui` 证据；仅协议接收覆盖时保持部分状态。
4. 全部平台支持的发送组件均有 `plugin-e2e-outbound` 证据。
5. 单元测试覆盖转换及 API 形状边界。
6. 适配器文档如实列出每个阻塞或跳过事项。

若任一声明能力仅由 `adapter-live` 或 `unit` 覆盖，适配器状态必须保持部分迁移。
