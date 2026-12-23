# WhatsApp EBA 适配器

适配器目录：`src/langbot/pkg/platform/adapters/whatsapp/`

清单名称：`whatsapp-omni`

状态：社区维护（清单中 `spec.community_maintained: true`）。这是面向 WhatsApp Business Cloud API 的新式 EBA 适配器（仅使用 Meta 官方 API；无非官方 Web 协议）。自动化测试覆盖位于 `tests/unit_tests/platform/test_whatsapp_eba_adapter.py`；下方证据列使用适配器索引中定义的等级。

## 配置

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `webhook_url` | 否 | 由 LangBot 生成。由于清单声明了 `webhook-url` 配置项，WebUI 会显示它。将其复制到 Meta App Dashboard 的 WhatsApp > Configuration > Webhook 中。 |
| `access_token` | 是 | 企业电话号码的永久访问令牌。用于发送消息及下载媒体。 |
| `phone_number_id` | 是 | WhatsApp > API Setup 中显示的电话号码 ID，**不是**电话号码本身。其他电话号码 ID 的 Webhook 负载会被忽略。 |
| `waba_id` | 是 | WhatsApp Business Account ID，用于列出消息模板。 |
| `verify_token` | 是 | 在 Meta App Dashboard 中输入的令牌。 |
| `app_secret` | 是 | App settings > Basic（应用设置 > 基础）。用于验证 `X-Hub-Signature-256`。 |
| `graph_api_version` | 否 | 每次请求使用的 Meta Graph API 版本。默认 `v27.0`。 |
| `fallback_template_name` | 否 | 24 小时客服窗口关闭后发送的模板。为空则发送失败。 |
| `fallback_template_language` | 否 | 备用模板的语言代码。默认 `en_US`。 |
| `max_media_bytes` | 否 | 内联媒体字节数上限。默认 `10485760`。不超过此大小的入站媒体下载到消息中；更大的资产按需流式读取。 |

### Webhook

入站消息到达共享统一 Webhook `/bots/<bot_uuid>`（GET + POST）。没有适配器独立端口。

- **GET 握手**：`hub.mode=subscribe` 且 `hub.verify_token` 匹配时，以纯文本返回原始 `hub.challenge`。不匹配返回 403。
- **POST 签名**：请求必须携带 `X-Hub-Signature-256: sha256=<hmac-sha256 of the raw body keyed by the App Secret>`。签名缺失或无效时返回 401 拒绝。
- **请求体大小**：超过 4 MiB 的请求体返回 413 拒绝。
- **确认**：适配器在开始任何工作前先返回 200，因为 Meta 对任何非 200 响应都会重试，最长 7 天。
- **重试**：按消息 ID 和（消息 ID、状态）分别对投递去重。
- **外部负载**：忽略元数据含其他电话号码 ID 的负载。

## 事件

| 事件 | 证据 | 说明 |
| --- | --- | --- |
| `message.received` | unit | 文本、媒体、位置、联系人、外部交互回复及模板快捷回复按钮均转换为 `MessageReceivedEvent`。Webhook 未携带电话号码时，发送者回退为企业作用域用户 ID。旧版 `FriendMessage` / `GroupMessage` 监听器仍接收转换后的事件。 |
| `message.reaction` | unit | 入站 `reaction` 消息转换为 `MessageReactionEvent`；Meta 以空 emoji 报告已移除的回应，映射为 `is_add=False`。 |
| `interaction.callback` | unit | 点击机器人通过 `send_interaction` 发送的回复按钮或列表项会转换为 `InteractionCallbackEvent`。回调令牌包含在回复 ID 内，优先使用 Core 保存的投递目标，而非入站聊天 ID。 |
| `platform.specific` | unit | 投递状态更新（sent/delivered/read/played/failed）以 `platform.specific` 事件提供，动作为 `whatsapp.status`；订单、系统及不支持的消息分别使用 `whatsapp.order`、`whatsapp.system` 和 `whatsapp.unsupported`。状态 Webhook 永不使消息状态倒退。测试套件断言 `whatsapp.order`、`whatsapp.system` 和 `whatsapp.status`；未断言 `whatsapp.unsupported` 分支。 |

`interaction.callback` 已在清单中声明，但在 [01-event-system](../01-event-system.md) 的通用事件矩阵中没有对应行。

### 不产生的事件

| 事件 | 证据 | 说明 |
| --- | --- | --- |
| `message.edited` | not-supported | WhatsApp 没有消息编辑功能，适配器不发出该事件。 |
| `message.deleted` | not-supported | WhatsApp 没有消息删除功能，适配器不发出该事件。 |
| `feedback.received` | not-supported | 未在清单中声明，适配器不发出。 |
| `group.member_joined`, `group.member_left`, `group.member_banned`, `group.member_unbanned`, `group.info_updated` | not-supported | 适配器不暴露群组 API，也不发出群成员或群组元数据事件。 |
| `friend.request_received`, `friend.added`, `friend.removed` | not-supported | 未在清单中声明，适配器不发出；没有好友或个人资料 API。 |
| `bot.invited_to_group`, `bot.removed_from_group` | not-supported | 适配器不暴露群组 API，也不发出机器人群成员身份事件。 |
| `bot.muted`, `bot.unmuted` | not-supported | 未在清单中声明，适配器不发出。 |

## 通用 API

| API | 证据 | 说明 |
| --- | --- | --- |
| `send_message` | unit | 发送有序的 Cloud API 请求列表。文本按 4096 字符拆分；组件带 URL 时通过链接发送媒体，否则通过上传发送。群组目标使用群组接收方类型；企业作用域用户 ID 目标使用 `recipient` 字段。返回最后一个携带 `wamid` 的响应中的该 ID。 |
| `reply_message` | unit | 回复触发事件；`quote_origin=True` 将原始消息 ID 作为 Cloud API 的 `context` 附加。源无法解析目标时抛出 `NotSupportedError`。 |
| `upload_file` | unit | 上传字节并返回用于发送资产的媒体 ID。 |
| `call_platform_api` | unit | 仅派发清单中声明的动作；未知动作抛出 `NotSupportedError`。 |
| `send_interaction` | unit | 动作转换为回复按钮（最多 3 个），单个 `select` 字段转换为列表（最多 10 行）。Host 回调令牌编码到回复按钮 ID 或列表项 ID 中。 |
| `get_interaction_capabilities` | unit | 声明支持 `select` 字段，不支持动作样式，`supports_updates=False`，最多 1 个字段、10 个选项、3 个动作，不支持 Markdown，提供文本备用内容。 |
| `edit_message` | not-supported | WhatsApp 没有消息编辑功能；抛出 `NotSupportedError`。 |
| `delete_message` | not-supported | WhatsApp 没有消息删除功能；抛出 `NotSupportedError`。 |
| `forward_message` | not-supported | 此适配器未实现；抛出 `NotSupportedError`。 |
| `get_message` | not-supported | 此适配器未实现；抛出 `NotSupportedError`。 |
| `get_group_info`, `get_group_list`, `get_group_member_list`, `get_group_member_info`, `set_group_name`, `mute_member`, `unmute_member`, `kick_member`, `leave_group` | not-supported | 所有群组 API 均抛出 `NotSupportedError`；适配器没有群组管理接口。 |
| `get_user_info` | not-supported | 无个人资料查询 API；联系人名称来自 Webhook。抛出 `NotSupportedError`。 |
| `get_friend_list` | not-supported | 适配器不暴露联系人列表 API；抛出 `NotSupportedError`。 |
| `get_file_url` | not-supported | 媒体下载 URL 需要访问令牌，且在 5 分钟后过期，因而不能提供普通 URL；抛出 `NotSupportedError`。单元测试套件断言该异常。 |
| `update_interaction` | not-supported | 已发送的 WhatsApp 消息无法编辑，因此交互从不更新；抛出 `NotSupportedError`。 |

不支持流式输出：`is_stream_output_supported()` 返回 `False`，回复以完整内容一次发送。

### 客服窗口

自由格式消息只能在 24 小时客服窗口内发送，每条用户消息都会开启该窗口。窗口之外仅允许发送已批准的模板消息。

- 配置了 `Fallback Template Name` 时，适配器改为发送该模板：回复文本成为其唯一正文参数，没有变量的模板会以无参数重试。同一回复中的媒体被丢弃，并发出警告。
- 未配置备用模板时，发送失败并返回 Meta 的重新互动错误 `131047`。
- 适配器跟踪每个聊天最后一次入站的时间戳，并在 Meta 以 `131047` 拒绝自由格式消息时也进行回退。

### 寻址

采用 WhatsApp 用户名的用户，其 Webhook 不含电话号码。适配器按企业作用域用户 ID（BSUID）寻址，并通过 `recipient` 字段而非 `to` 向其发送。

## 平台 API

| 动作 | 证据 | 说明 |
| --- | --- | --- |
| `send_template` | unit | 发送模板消息，这是 24 小时窗口之外唯一允许发送的种类。要求目标（`to` 或 `target_id`）及 `name`；`language` 默认 `en_US`，`body_parameters` 可选。 |
| `send_interactive_buttons` | unit | 发送最多三个回复按钮。测试套件断言三个按钮的限制及必填正文；渲染后的负载形状通过 `send_interaction` 覆盖，而不是通过此动作。 |
| `send_interactive_list` | blocked | 发送最多十行的列表，分布于最多十个区段。单元测试套件未调用此动作，也没有 Meta 凭据可进行真实调用。 |
| `mark_as_read` | unit | 将一条入站消息标记为已读。 |
| `get_media_url` | blocked | 将媒体 ID 解析为下载 URL 及元数据。单元测试套件未调用此动作，也没有 Meta 凭据可进行真实调用。 |
| `get_phone_number_info` | unit | 返回企业电话号码详情。 |
| `get_business_profile` | blocked | 返回公开企业资料。单元测试套件未调用此动作，也没有 Meta 凭据可进行真实调用。 |
| `list_templates` | blocked | 列出企业账号的消息模板。单元测试套件未调用此动作，也没有 Meta 凭据可进行真实调用。 |

### 强制实施的 Meta 限制

| 限制项 | 值 |
| --- | --- |
| 文本正文 | 4096 字符 |
| 媒体说明 | 1024 字符 |
| 回复按钮 | 最多 3 个，ID 最多 256 字符，标题最多 20 字符 |
| 列表区段 | 最多 10 个 |
| 列表行 | 全部区段合计最多 10 行 |
| 列表行 ID | 200 字符 |
| 列表行标题 | 24 字符 |
| 列表行说明 | 72 字符 |
| 列表区段标题 | 24 字符 |
| 列表按钮标签 | 20 字符 |
| 交互头部 | 60 字符 |
| 交互尾部 | 60 字符 |
| 图片 | 5 MB |
| 音频 | 16 MB |
| 视频 | 16 MB |
| 文档 | 100 MB |
| 贴纸 | 500 KB |

## 组件

| 接收组件 | 证据 | 说明 |
| --- | --- | --- |
| `Source` | unit | 使用 Cloud API 消息 ID（`wamid.*`）及负载时间戳。 |
| `Plain` | unit | 保留文本正文，入站交互回复或模板快捷回复按钮变为 `Plain`。 |
| `Quote` | unit | 入站 `context.id` 转为原始链为空的 `Quote`；WhatsApp 自身渲染引用消息。 |
| `Image` | unit | 下载入站图片和贴纸媒体，以 base64 data URL 内联。 |
| `Voice` | unit | 入站音频转为 `Voice`。 |
| `File` | unit | 入站视频及文档转为带名称与大小的 `File`。无法下载的媒体延迟为仅含 ID 的 `File`，由 `open_file_stream` 按需解析。 |
| `Unknown` | unit | 位置与联系人转为可读的 `Unknown` 文本。无法识别的入站类型回退为 `Unknown` 而非崩溃的逻辑已实现，但测试套件未断言。 |
| 混合链 | unit | 已断言 `Source` + `Quote` + `Plain` 的顺序。入站媒体后附加的媒体说明 `Plain` 未被测试套件断言。 |
| `At`, `AtAll` | not-supported | 入站链由 `Source`、可选 `Quote` 及一个内容组件构成；适配器不产生提及组件。 |
| `Face` | not-supported | 入站贴纸转换为 `Image` 而非 `Face`。 |
| `Forward` | not-supported | 没有入站消息类型映射为 `Forward`。 |

| 发送组件 | 证据 | 说明 |
| --- | --- | --- |
| `Plain` | unit | 作为 Cloud API 文本请求发送，按 4096 字符拆分。 |
| `At` | unit | 渲染为普通 `@<display or target>` 文本；此路径中 WhatsApp 不渲染提及标记。 |
| `Image` | unit | 组件携带 URL 时通过链接发送，否则上传并通过媒体 ID 发送。 |
| `Voice` | unit | 检测格式后作为音频消息上传。 |
| `File` | unit | 上传并作为带文件名的文档发送。 |
| `Quote` | unit | 第一个出站请求将被引用的消息 ID 作为 `context` 携带。 |
| 混合链 | unit | 一条链变成有序的请求列表：断言文本、图片、音频及文档的顺序。 |
| 任何其他组件 | unit | 不支持的组件在投递前以 `NotSupportedError` 拒绝。 |
| `AtAll`, `Face`, `Forward`, `Unknown` | blocked | 转换器将其渲染为文本（并展开转发节点的链），但单元测试套件未覆盖，也没有 Meta 凭据可验证渲染。 |

## 已知限制

- 不支持流式输出；回复以完整内容一次发送。
- 无消息编辑或删除功能。
- 无群成员 API；所有群组 API 抛出 `NotSupportedError`。
- 无个人资料查询 API；联系人名称来自 Webhook。
- 媒体下载 URL 需要访问令牌且 5 分钟后过期，所以不支持 `get_file_url`，适配器自行下载或流式读取媒体。
- 投递状态事件（`whatsapp.status`）无法到达 Pipeline；仅 Agent、事件处理器、工作流及插件监听器可见。
- 群组消息映射为群聊。
- `send_interaction` 拒绝群组目标：Meta 不允许在群组发送中使用交互消息，且适配器侧的备用文本永不会被当作待处理交互的答案消费。
- Core 为交互保存的投递目标保留在内存中，因此重启后回调回退到点击者所在聊天。Core 按已持久化的对话 ID 验证此值，因此重启前发送的跨目标交互可能被拒绝。

## 验证记录

测试日期：2026-12-11

端点/模拟器：无。没有 Meta 凭据，因此未联系任何真实或模拟 WhatsApp Business Cloud API 端点。

**此环境没有可用的 virtualenv，因此单元测试套件尚未执行。本文中的 `unit` 证据为已编写、尚未运行。** 它描述 `tests/unit_tests/platform/test_whatsapp_eba_adapter.py` 所断言的内容，而非实际观测的测试结果。

可用于运行该套件的命令：

```bash
uv run pytest tests/unit_tests/platform/test_whatsapp_eba_adapter.py
```

独立运行时命令：未运行。此适配器不存在插件 E2E 证据。

探测插件：未使用。

证据 JSONL 路径：无；未生成证据文件。

破坏性操作：无。

阻塞项：

- 全部 `plugin-e2e-ui`、`plugin-e2e-protocol`、`plugin-e2e-outbound` 及 `adapter-live` 证据：阻塞，因为无 Meta 凭据（访问令牌、电话号码 ID、WhatsApp Business Account ID、验证令牌、App Secret）。
- 单元测试套件本身的执行：此环境中阻塞，因为无可用的 virtualenv。
- 群组消息映射：未针对真实群组验证。
- `send_interactive_list`、`get_media_url`、`get_business_profile`、`list_templates`：单元测试套件未调用，未在真实环境验证。
- 出站 `AtAll`、`Face`、`Forward` 及 `Unknown` 的渲染：单元测试套件未覆盖，未在真实环境验证。
- 入站媒体说明及 `whatsapp.unsupported` 动作：单元测试套件未断言。
