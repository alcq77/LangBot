# Lark / 飞书 EBA 适配器迁移记录

状态：已迁移，具有单元测试覆盖及部分实时插件端到端测试。
LangBot 组织测试应用中，WebSocket 文本曾一次到达独立 Runtime；
但最近真实 UI 入站图片/文件尝试未到达本地适配器日志，因此媒体接收尚未达到发布完成标准。

适配器目录：`src/langbot/pkg/platform/adapters/lark/`

## 变更内容

Lark/飞书适配器现具有 Event-Based Agents 适配器包，包括：

- `manifest.yaml`：适配器元数据、配置、事件、通用 API、平台专属 API、应用类型及通信模式。
- `adapter.py`：自建/商店应用令牌处理、WebSocket 长连接启动、Webhook 回调处理、卡片反馈、流式卡片回复及 EBA 分派。
- `event_converter.py`：从飞书原生事件转换至通用 EBA 事件。
- `message_converter.py`：飞书文本/post/图片/文件/音频载荷与通用 `MessageChain` 组件互转。
- `api_impl.py`：通用 EBA API 实现。
- `platform_api.py`：飞书专属 `call_platform_api` 操作。

旧版 `lark` 适配器仍可用，EBA 适配器独立注册为 `lark-omni`。

## 配置

| 字段 | 必填 | 备注 |
|-------|----------|-------|
| `app_id` | 是 | 飞书/Lark 应用 App ID。 |
| `app_secret` | 是 | 飞书/Lark 应用 App Secret。 |
| `bot_name` | 是 | 必须与机器人名称匹配，以识别群组提及。 |
| `enable-webhook` | 是 | `false` 使用 WebSocket 长连接；`true` 使用 Request URL/Webhook 回调。 |
| `webhook_url` | 否 | Webhook 模式生成的回调 URL。 |
| `encrypt-key` | 否 | 启用事件加密时的 Webhook 解密密钥。 |
| `enable-stream-reply` | 是 | 通过更新飞书卡片启用流式回复。 |
| `app_type` | 否 | 自建应用使用 `self`；商店应用使用 `isv`。 |
| `bot_added_welcome` | 否 | 机器人被添加事件后发送的可选群欢迎消息。 |

## 应用和通信模式

| 模式 | 支持 | 实现 |
|------|---------|----------------|
| 自建应用 | 已实现 | 使用飞书 SDK 客户端的标准应用凭据和租户令牌行为。 |
| 商店应用 | 已实现 | 构建 ISV 客户端、请求应用 ticket，并通过每租户缓存解析应用/租户访问令牌。 |
| WebSocket 长连接 | 已实现 | 通过 `lark_oapi.ws.Client` 注册 `im.message.receive_v1` 和卡片操作回调。 |
| Webhook Request URL | 已实现 | 处理 URL 验证、加密载荷、消息事件、应用 ticket 事件、机器人被添加事件及卡片操作反馈。 |

## 支持事件

| 事件 | 支持 | 证据 |
|-------|---------|----------|
| `message.received` | 已实现 | 私聊及群聊原生事件转换为通用 EBA 事件获单元测试覆盖。 |
| `bot.invited_to_group` | 已实现 | Webhook 机器人被添加事件映射至通用机器人邀请事件及可选欢迎消息发送。 |
| `platform.specific` | 已实现 | 未知回调事件保留为 `platform.specific`。 |
| `FeedbackEvent` | 兼容事件 | 卡片按钮反馈仍经已有 SDK `FeedbackEvent` 类型分派。 |

对于私聊及群聊消息，`MessageReceivedEvent.thread_id` 在可用时携带字符串形式的飞书 `message.thread_id`。
仅有父消息和根消息 ID 时仍为 `None`。

## 接收组件

| 组件 | 支持 | 证据 |
|-----------|---------|----------|
| `Source` | 支持 | 单元测试覆盖；实时私聊文本证据。 |
| `Plain` | 支持 | 文本及 post 载荷转换为通用文本；实时私聊文本证据。 |
| `At` | 支持 | 飞书提及映射至包含用户 ID 和显示名称的通用 `At`。 |
| `AtAll` | 支持 | `user_id=all` 映射至通用 `AtAll`。 |
| `Image` | 支持 | 图片载荷通过消息资源 API 下载并映射至通用 `Image`；已尝试真实 UI 图片发送，但尚未在本地插件证据中观测到。 |
| `Voice` | 支持 | 音频载荷通过消息资源 API 下载并映射至通用 `Voice`。 |
| `File` | 支持 | 文件载荷通过消息资源 API 下载并映射至通用 `File`；已尝试真实 UI 文件发送，但尚未在本地插件证据中观测到。 |
| `Quote` | 支持 | 父消息/线程回复查询将引用内容映射至通用 `Quote`。 |
| `Face` | 无原生通用映射 | 此处飞书表情/贴纸未以可移植通用 `Face` 组件暴露。 |
| `Forward` | 入站不支持 | 飞书在此适配器中未暴露可移植结构化转发事件。 |

## 发送组件

| 组件 | 支持 | 证据 |
|-----------|---------|----------|
| `Plain` | 支持 | 单元测试覆盖；发送飞书 `text`。 |
| `At` | 支持 | 单元测试覆盖；发送飞书 `post` at 元素。 |
| `AtAll` | 支持 | 单元测试覆盖；发送飞书 `post` at-all 元素。 |
| `Image` | 支持 | 上传图片资源并发送飞书 `image`。 |
| `Voice` | 支持 | 上传 OPUS/音频资源并发送飞书 `audio`。 |
| `File` | 支持 | 上传文件资源并发送飞书 `file`。 |
| `Quote` | 支持/回退 | 发送引用标记及原始内容。 |
| `Face` | 不支持 | 无可移植发送映射。 |
| `Forward` | 扁平化回退 | 将转发节点扁平化为文本/媒体消息。 |

## 通用 API

| API | 支持 | 备注 |
|-----|---------|-------|
| `send_message` | 支持 | 支持私聊/open_id 及群聊/chat_id 目标；实时插件出站组件遍历产生了可见飞书消息。 |
| `reply_message` | 支持 | 回复源飞书消息；已修复从旧版封装源事件恢复原生飞书消息 ID。 |
| `get_message` | 缓存/API 支持 | 尽可能返回缓存入站事件，并将未缓存的飞书消息 API 条目转换为通用 `MessageReceivedEvent`。 |
| `get_group_info` | 支持 | 使用缓存群组或飞书聊天元数据。 |
| `get_group_member_info` | 有限 | 可用时使用缓存用户数据。 |
| `get_user_info` | 有限 | 可用时使用缓存用户数据。 |
| `get_file_url` | 有限 | 从已下载入站资源返回 `file://` 路径；远程飞书资源下载使用平台专属 API 参数。 |
| `call_platform_api` | 支持 | 见下文。 |

## 平台专属 API

| 操作 | 支持 | 证据 |
|--------|---------|----------|
| `check_tenant_access_token` | 支持 | 单元测试覆盖。 |
| `refresh_app_access_token` | 支持 | 商店应用令牌路径已实现。 |
| `refresh_tenant_access_token` | 支持 | 商店应用租户令牌路径已实现。 |
| `get_chat` | 支持 | 飞书聊天元数据 API 封装。 |
| `get_message` | 支持 | 飞书消息 API 封装，对插件调用提供 JSON 安全返回值。 |
| `get_message_resource` | 支持 | 飞书消息资源下载封装。 |

## 端到端证据

当前代码层证据：

- `tests/unit_tests/platform/test_lark_eba_adapter.py`
- `PYTHONPATH=sdk/src uv run pytest tests/unit_tests/platform/test_lark_eba_adapter.py -q`

2026 年 5 月 11 日采集的实时证据：

- 独立 Runtime：`uv run lbp rt --ws-control-port 5400 --ws-debug-port 5401 --skip-deps-check`
- LangBot：`uv run main.py --standalone-runtime --debug`
- 插件：`LangBot__EBAEventProbe`
- 飞书组织/应用：LangBot 组织，`LangBotDev` 私聊。
- 观测到的插件 JSONL：一个带 `Source + Plain` 的私聊 `MessageReceived` 事件；
  插件 API 探针随后覆盖机器人发现、机器人信息、`send_message`、
  出站组件遍历、存储/列表 API 及安全平台 API 调用。
- 修复后真实 UI 发送尝试：私聊文本、本地文件、图片/视频图片上传。
  这些出现在飞书客户端，但运行期间未在本地 JSONL 中追加新的 `EBAEventProbe` 记录。
- 实时测试产生的修复：回复路径现从旧版封装源事件提取原生飞书 `message_id`；
  WebSocket 回调调度至适配器事件循环，而非假定 SDK 回调具有运行中的 asyncio 循环；
  平台 API 结果转换为 JSON 安全值。

标记发布完成前仍需的实时端到端事项：

- LangBot 组织中的 WebSocket 自建应用：回调循环修复后重复私聊文本，
  另加由 `EBAEventProbe` 接收的私聊图片/文件/音频和群提及消息。
- LangBot 组织中的 Webhook 自建应用：URL 验证加由 `EBAEventProbe` 接收的文本/图片/文件消息。
- 商店应用令牌路径：至少通过 `call_platform_api` 获取令牌/执行租户令牌安全 API；
  若有 LangBot 组织商店应用夹具，则完整消息端到端测试。
- 出站组件遍历：文本、提及、全体提及、图片、文件、飞书接受该夹具时的语音、引用/回退、转发/回退。
- 安全平台 API 遍历：令牌检查、聊天元数据、消息查询及使用真实入站 ID 的消息资源下载。

## 已知限制

- 商店应用实时端到端需要真实 ISV 应用 ticket/租户安装夹具。
- 当前 LangBot 组织 WebSocket 运行成功连接，但未将最近 UI 发送的图片/文件尝试投递到本地插件证据；
  这阻塞发布完成的媒体验收。
- 飞书原生表情/贴纸语义未表示为通用 `Face`。
- 此适配器未声明有破坏性的组织或聊天变更。

### 聊天活动进度

启用流式时，`reply_progress` 创建或更新入站消息的回复卡片。
首个模型响应采用临时进度卡片；工具及检索里程碑使用立即更新，并与模型分块串行化。
最终文本替换进度并清除卡片状态。
首个分块前的文本中断完成同一卡片。
可选进度失败不会在每次工具调用时重试。
非流式回复保留普通通知消息。

`tests/unit_tests/platform/test_lark_activity.py` 通过模拟飞书 API 覆盖此协议；
不证明真实飞书客户端渲染或投递。
