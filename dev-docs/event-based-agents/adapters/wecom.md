# 企业微信 EBA 适配器

## 状态

企业微信应用消息现拥有 EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/wecom/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
└── types.py
```

适配器注册为 `wecom-omni`。

本记录涵盖常规企业微信应用消息适配器。企业微信智能机器人（`wecombot-omni`）采用不同协议流程，单独记录于 `wecombot.md`。微信客服（`wecomcs`）仍为独立的后续迁移项目。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `webhook_url` | 否 | `""` | 复制到企业微信应用回调设置的统一 Webhook URL。 |
| `corpid` | 是 | `""` | 企业微信企业 ID。 |
| `secret` | 是 | `""` | 企业微信应用密钥。 |
| `token` | 是 | `""` | 企业微信回调令牌。 |
| `EncodingAESKey` | 是 | `""` | 企业微信回调加密密钥。 |
| `contacts_secret` | 否 | `""` | 基于通讯录的辅助 API 使用的通讯录密钥。 |
| `api_base_url` | 否 | `https://qyapi.weixin.qq.com/cgi-bin` | 企业微信 API 基础 URL，可为代理/专网部署覆盖。 |

## 事件

企业微信声明以下 EBA 事件：

- `message.received`
- `platform.specific`

`message.received` 当前覆盖文本及图片应用回调。其他企业微信回调类型以 `platform.specific` 暴露，使插件能检查原始结构化载荷而不导致通用消息路径崩溃。

## 通用 API

| API | 状态 | 说明 |
|-----|--------|-------|
| `send_message` | 支持 | 仅私聊/个人目标。`target_id` 必须为 `user_id|agent_id`。支持文本、图片、语音、文件、扁平化转发及引用兜底。 |
| `reply_message` | 支持 | 回复 `source_platform_object` 中原始企业微信发送者及应用 Agent。 |
| `get_message` | 支持缓存 | 按消息 ID 返回缓存入站 `MessageReceivedEvent`。 |
| `get_user_info` | 支持 | 优先使用缓存事件用户，再调用企业微信 `user/get`。 |
| `get_friend_list` | 部分支持 | 返回此适配器实例观察到的用户。完整通讯录列表未声明为通用覆盖。 |
| `call_platform_api` | 支持 | 见下文。 |
| `edit_message` | 不支持 | 企业微信应用消息未提供已发送消息的通用编辑端点。 |
| `delete_message` | 不支持 | 企业微信应用消息未提供已发送消息的通用删除端点。 |
| `get_group_info` / 成员 API | 不支持 | 此处处理的常规企业微信应用回调为私聊用户消息，并非群聊机器人消息。 |
| `upload_file` / `get_file_url` | 不作为通用 API 支持 | 发送图片/语音/文件组件时内部使用企业微信媒体上传；不暴露可移植的独立通用文件 URL。 |

## 平台专属 API

`call_platform_api(action, params)` 支持：

- `check_access_token`
- `refresh_access_token`
- `get_user_info`
- `send_to_all`

`send_to_all` 需要已配置具有适当通讯录可见范围的 `contacts_secret`，真实测试应将其视作大范围发送操作。

## 单元验证

覆盖命令：

```bash
uv run pytest tests/unit_tests/platform/test_wecom_eba_adapter.py
```

单元测试覆盖：

- Manifest 事件/API/平台操作与适配器声明一致。
- 文本、图片、语音、文件、引用兜底及字节安全文本拆分的出站组件转换。
- 文本回调转换为 `MessageReceivedEvent`。
- 旧版 `FriendMessage` 兼容性。
- EBA 监听器分发及入站消息/用户缓存。
- 针对模拟企业微信客户端的 `send_message`、`reply_message` 及安全平台 API 分发。

## 独立 Runtime 插件 E2E 记录

2026 年 5 月 27 日，使用 `EBAEventProbe`、SDK 独立运行时、LangBot Core 和真实企业微信桌面客户端，在服务端测试环境完成验证。

```bash
cd LangBot/sdk
uv run python -m langbot_plugin.cli.__init__ rt --debug-only --ws-control-port 5400 --ws-debug-port 5401 --skip-deps-check

cd LangBot
uv run main.py --standalone-runtime

cd data/plugins/LangBot__EBAEventProbe
EBA_PROBE_API=1 EBA_PROBE_COMPONENT_SWEEP=1 EBA_PROBE_PLATFORM_API=1 \
uv --project /absolute/path/to/LangBot/sdk run python -m langbot_plugin.cli.__init__ run
```

证据：

- JSONL：`data/temp/wecom_eba_plugin_probe.jsonl`
- 机器人：`wecom-omni`
- 客户端：真实企业微信桌面客户端
- 环境：`dev.rockchin.top` 测试服务器

观察并验证：

- 真实企业微信私聊用户消息以 `MessageReceived` 到达插件，包含 `adapter_name=wecom-omni`、通用发送者/会话字段及 `Source + Plain`。
- 通过独立运行时成功调用 SDK API，包括 `get_langbot_version`、`get_bots`、`get_bot_info`、`send_message`、插件/Workspace 存储，以及 manifest/list API。
- 通过插件路径成功检查缓存消息/用户数据及声明的安全平台 API 操作。

更严格的验收仍需要：

- 发送私聊图片并确认通用 `Image` 到达插件。
- 由插件对文本及一种媒体组件调用 `send_message` 和 `reply_message`，然后验证企业微信客户端收到机器人输出。
- 仅在一次性可见通讯录范围内执行 `send_to_all`。
- 若可行，触发一次非文本/图片回调，并确认转为 `PlatformSpecificEventReceived`。

## 当前验收

当前状态为 **部分 EBA 验收**。

受阻事项：

- 本轮未完成真实入站图片/语音/文件证据。
- 旧版 `WecomClient.get_message()` 路径不存在入站语音/文件回调解析，因此 EBA 适配器尚未声明接收这些组件。
- 群/成员/管理 API 不适用于该常规企业微信应用消息适配器。
