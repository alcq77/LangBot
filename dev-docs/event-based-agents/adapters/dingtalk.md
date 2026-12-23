# 钉钉 EBA 适配器迁移记录

状态：已迁移，有部分插件 E2E 证据。

适配器目录：`src/langbot/pkg/platform/adapters/dingtalk/`

## 变更内容

钉钉适配器现在拥有基于事件的 Agent 适配器包：

- `manifest.yaml`：适配器元数据、配置、事件、通用 API 及平台专属 API。
- `adapter.py`：钉钉客户端启动、原生回调处理、旧版兼容性及 EBA 分发。
- `event_converter.py`：将钉钉原生事件及卡片回调转换为通用 EBA 事件。
- `message_converter.py`：在钉钉消息载荷与通用 `MessageChain` 组件间转换。
- `api_impl.py`：通用 EBA API 实现。
- `platform_api.py`：钉钉专属 `call_platform_api` 操作。

旧版钉钉 HTTP 客户端现在从主动发送方法返回成功的 JSON 响应体，并在非 200 响应时抛出带响应详情的错误。

## 配置

| 字段 | 必填 | 说明 |
|-------|----------|-------|
| `client-id` | 是 | 钉钉机器人/客户端标识符。 |
| `client-secret` | 是 | 钉钉客户端密钥。 |
| `robot-code` | 是 | 发送 API 使用的机器人编码。 |
| `robot-name` | 否 | 用于机器人提及/自身过滤及显示。 |
| `encrypt-key` | 否 | 已配置时的钉钉回调加密密钥。 |
| `verification-token` | 否 | 已配置时的钉钉回调验证令牌。 |

## 支持的事件

| 事件 | 支持状态 | 证据 |
|-------|---------|----------|
| `message.received` | 已实现 | `plugin-e2e-ui` 私聊文本和表情作为文本。 |
| `feedback.received` | 单元测试覆盖 | 含类似反馈值（`like`、`dislike`、`cancel` 或 `1`/`2`/`3`）的钉钉卡片回调操作映射为 `FeedbackReceivedEvent`。其他卡片操作仍为 `platform.specific`。 |
| `platform.specific` | 已实现 | 非反馈卡片回调及未映射的回调/消息形态以结构化平台专属事件发出。 |

## 接收组件

| 组件 | 支持状态 | 证据 |
|-----------|---------|----------|
| `Source` | 支持 | `plugin-e2e-ui` 私聊消息。 |
| `Plain` | 支持 | `plugin-e2e-ui` 私聊文本。钉钉表情当前以普通文本（如 `[smile]`）到达。 |
| `At` | 转换器路径 | 最近一次运行未完成群聊触发。 |
| `AtAll` | 仅兜底/发送侧 | 未完成入站验证。 |
| `Image` | 支持 | 真实钉钉 Mac 私聊图片上传以通用 `Image` 到达插件。 |
| `Voice` | 转换器路径 | 未完成真实 UI 入站语音验证。 |
| `File` | 支持 | 真实钉钉 Mac 私聊文件上传以通用 `File` 到达插件。 |
| `Quote` | 转换器路径 | 未完成真实 UI 入站引用验证。 |
| `Face` | 无原生通用映射 | 钉钉表情被观察为 `Plain`，而非 `Face`。 |
| `Forward` | 不支持入站 | 钉钉未在此适配器中暴露可移植的结构化转发事件。 |

## 发送组件

| 组件 | 支持状态 | 证据 |
|-----------|---------|----------|
| `Plain` | 支持 | `plugin-e2e-outbound`。 |
| `At` | 支持或文本兜底 | `plugin-e2e-outbound`。 |
| `AtAll` | 兜底 | `plugin-e2e-outbound`。 |
| `Image` | 支持 | `plugin-e2e-outbound`。 |
| `File` | 支持 | `plugin-e2e-outbound`。 |
| `Quote` | 兜底 | `plugin-e2e-outbound`。 |
| `Face` | 兜底 | `plugin-e2e-outbound` 作为文本兜底。 |
| `Forward` | 扁平化兜底 | `plugin-e2e-outbound`。 |
| `Voice` | 兜底/依赖端点 | 未作为原生钉钉语音发送单独验证。 |

## 通用 API

| API | 支持状态 | 说明 |
|-----|---------|-------|
| `send_message` | 支持 | 通过 `EBAEventProbe` 验证。 |
| `reply_message` | 支持 | 通过引用/兜底发送路径验证。 |
| `get_message` | 基于缓存 | 要求此适配器进程已观察到消息。 |
| `get_group_info` | 基于缓存/可用时基于 API | 最新 UI 运行中未完成群聊路径。 |
| `get_group_list` | 钉钉 API 允许时支持 | 真实覆盖有限。 |
| `get_group_member_info` | 钉钉 API 允许时支持 | 真实覆盖有限。 |
| `get_user_info` | 支持 | 已验证私聊发送者路径。 |
| `get_friend_list` | 有限 | 钉钉未暴露可移植好友列表的等效接口。 |
| `get_file_url` | 支持媒体/文件标识符 | 真实入站文件在转换后的 `File` 组件中产生平台文件 URL。 |
| `call_platform_api` | 支持 | 已验证安全操作 `check_access_token`。 |

## 平台专属 API

| 操作 | 支持状态 | 证据 |
|--------|---------|----------|
| `check_access_token` | 支持 | `plugin-e2e`。 |
| `refresh_access_token` | 支持 | 已实现；最近一次插件运行未单独复现。 |
| `get_file_url` | 支持 | 真实入站文件在转换后的 `File` 组件中产生平台文件 URL。 |
| `get_audio_base64` | 支持 | 需要真实入站音频/媒体 ID。 |
| `download_image_base64` | 支持 | 真实入站图片以 `Image` 到达插件；未完成独立图片下载 API 重放。 |

## 端到端证据

证据文件：

- 文本/API/组件 JSONL：`data/temp/dingtalk-plugin-e2e-20260510-rerun.jsonl`
- 真实 UI 入站媒体 JSONL：`data/temp/dingtalk-plugin-e2e-media-ui.jsonl`

已验证：

- `LangBot Team` 组织中的钉钉 Mac 私聊通过 LangBot 独立运行时及 `EBAEventProbe` 产生 `MessageReceived`。
- 普通文本的通用消息链为 `Source + Plain`。
- 钉钉表情以 `Source + Plain` 接收，而非通用 `Face`。
- 真实钉钉 Mac 私聊图片上传以 `Source + Image` 接收。
- 真实钉钉 Mac 私聊文件上传以 `Source + File` 接收。
- 插件发送钉钉中可见的出站文本、提及/兜底、图片、引用/兜底、文件及转发/兜底消息。
- 插件调用安全 SDK 及钉钉平台 API。

未完成：

- 真实 UI 入站语音。
- 真实 UI 入站引用。
- 真实提及机器人的群聊触发。
- 破坏性或改变组织状态的 API。
