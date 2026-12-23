# QQ 官方机器人 EBA 适配器

适配器目录：`src/langbot/pkg/platform/adapters/qqofficial/`

Manifest 名称：`qqofficial-omni`

状态：部分迁移。EBA 适配器结构、Manifest、转换器、缓存支持的安全 API、平台 API 映射、
单元测试及直接实时探针框架已就绪。
`dev.rockchin.top` 上的真实 QQ 官方 WebSocket 机器人收到入站用户消息，
驱动 LangBot 进入正常流水线路径；测试环境模型服务对 `deepseek-v3` 返回 `model_not_found`，
导致响应路径阻塞。

## 配置

| 字段 | 必填 | 备注 |
| --- | --- | --- |
| `appid` | 是 | QQ 官方应用 ID。 |
| `secret` | 是 | QQ 官方应用密钥。 |
| `token` | 是 | QQ 官方回调令牌。 |
| `enable-webhook` | 是 | 为 true 时使用 LangBot 统一 Webhook，否则使用 QQ WebSocket 网关。 |
| `enable-stream-reply` | 是 | QQ 官方端点支持时启用 C2C 流式回复。 |
| `webhook_url` | 否 | 由 LangBot 生成，Webhook 模式下复制至 QQ 官方回调设置。 |

## 事件

| 事件 | 证据 | 备注 |
| --- | --- | --- |
| `message.received` | adapter-live、单元测试 | `C2C_MESSAGE_CREATE`、`DIRECT_MESSAGE_CREATE`、`GROUP_AT_MESSAGE_CREATE`、`GROUP_MESSAGE_CREATE` 和 `AT_MESSAGE_CREATE` 映射至通用 `MessageReceivedEvent`。全群消息模式具有协议回归覆盖；下文较早的实时探针覆盖原始消息路径。 |
| `message.reaction` | 单元测试 | `MESSAGE_REACTION_ADD` 和 `MESSAGE_REACTION_REMOVE` 映射至通用 `MessageReactionEvent`。实时网关证据待补充。 |
| `group.member_joined` | 单元测试 | 当网关载荷携带群组/服务器/频道 ID 和成员 openid 时，`GUILD_MEMBER_ADD` 和 `GROUP_MEMBER_ADD` 映射至通用 `MemberJoinedEvent`。 |
| `group.member_left` | 单元测试 | `GUILD_MEMBER_REMOVE` 和 `GROUP_MEMBER_REMOVE` 映射至通用 `MemberLeftEvent`。实时网关证据待补充。 |
| `bot.invited_to_group` | 单元测试 | `GUILD_CREATE` 和 `GROUP_ADD_ROBOT` 映射至通用 `BotInvitedToGroupEvent`。 |
| `bot.removed_from_group` | 单元测试 | `GUILD_DELETE` 和 `GROUP_DEL_ROBOT` 映射至通用 `BotRemovedFromGroupEvent`。 |
| `platform.specific` | 单元测试 | 未映射的网关事件以结构化 `PlatformSpecificEvent` 发出；实时证据待补充。 |

## 全群消息

群主启用 QQ 的「接收全部消息」权限后，QQ 投递 `GROUP_MESSAGE_CREATE`，
其中包括提及机器人的消息。EBA 和旧版适配器均可通过 WebSocket 和统一 Webhook 接收此事件，
保留发送者的 `member_openid`（以较早的 `openid` 别名为回退），
并使用原始消息 ID 进行被动群回复。

普通消息和图片不会获得机器人 `At` 组件。
仅当 QQ 提供布尔值 `mentions[].is_you` 等于 `true`，
且文本中有匹配的原生 `<@ID>` 或 `<@!ID>` 标记时，全群消息才获得该组件。
仅移除机器人自身标记；其他成员的提及仍为文本。
昵称、单独的 `bot: true` 和外观看似提及的文本并不授权回复。
EBA 组件以适配器配置的机器人账户为目标，因此已有 `is_at_bot` 路由过滤器继续匹配。

要求 `is_at_bot` 的默认 EBA 群组路由仍排除未提及机器人的群消息。
自定义事件路由或插件订阅可以选择普通消息。
此变更不改变 QQ 权限、已有机器人配置、事件绑定或插件订阅。

`tests/unit_tests/platform/test_qqofficial_full_group_messages.py` 使用真实适配器及共享 QQ 解析器，
替换外部网关/下载/发送传输。覆盖文本、图片、自身/他人/未验证的提及、发送者别名、
旧版仅 @ 模式、私聊消息及被动回复目标。
这是协议回归覆盖，不是声称对整个上游构建进行了新一轮 QQ 实时探测。

## 通用 API

| API | 证据 | 备注 |
| --- | --- | --- |
| `send_message` | 单元测试、阻塞 | 通过已有 QQ 官方客户端发送私聊 C2C、群聊及仅文本频道消息。测试流水线在生成机器人回复前失败，因此实时出站 UI 验证待补充。 |
| `reply_message` | 单元测试、阻塞 | 可用时使用源 `QQOfficialEvent` 的消息 ID 回复。测试环境模型服务返回 `model_not_found`，阻塞实时回复。 |
| `get_message` | 单元测试 | 返回缓存入站 `MessageReceivedEvent`。 |
| `get_user_info` | 单元测试 | 返回缓存入站发送者。 |
| `get_friend_list` | 单元测试 | 返回缓存私聊发送者。 |
| `get_group_info` | 单元测试 | 返回入站事件的缓存群组/频道元数据。 |
| `get_group_member_info` | 单元测试 | 以通用成员形式返回缓存群发送者。 |
| `get_group_member_list` | 单元测试 | 返回适配器观测到的缓存群成员。 |
| `call_platform_api` | 单元测试、阻塞 | 已实现安全诊断操作；实时调用等待凭据。 |

## 平台 API

| 操作 | 证据 | 备注 |
| --- | --- | --- |
| `check_access_token` | 单元测试、阻塞 | 调用已有客户端令牌检查。 |
| `refresh_access_token` | 单元测试、阻塞 | 强制刷新令牌。 |
| `get_gateway_url` | 单元测试、阻塞 | 获取 WebSocket 网关 URL。 |
| `get_mode` | 单元测试 | 返回 Webhook 和流式回复模式。 |

## 组件

| 接收组件 | 证据 | 备注 |
| --- | --- | --- |
| `Source` | 单元测试 | 使用 QQ 消息/事件 ID 及时间戳。 |
| `Plain` | 单元测试 | 保留文本内容。 |
| `At` | 单元测试 | 群组和频道提及事件插入适配器机器人提及标记。 |
| `Image` | 单元测试 | QQ 图片附件 URL 转换为通用 `Image`；下载失败时回退至 URL。 |
| `Unknown` | 单元测试 | 不支持/空原生载荷变为 `Unknown`。 |
| `Voice`、`File`、`Quote`、`Face`、`Forward`、混合链 | 阻塞 | 当前原生解析器只暴露文本和图片附件；仍需验证实时端点行为。 |

| 发送组件 | 证据 | 备注 |
| --- | --- | --- |
| `Plain` | 单元测试、阻塞 | 通过私聊、群组或频道文本 API 发送。 |
| `At`、`AtAll` | 单元测试、阻塞 | 转换为可读提及文本。 |
| `Image` | 单元测试、阻塞 | 通过 QQ 官方 C2C 及群组目标富媒体上传/发送路径发送。 |
| `Voice` | 单元测试、阻塞 | 通过 QQ 官方 C2C 及群组目标富媒体上传/发送路径发送。 |
| `File` | 单元测试、阻塞 | 通过 QQ 官方 C2C 及群组目标富媒体上传/发送路径发送。 |
| `Quote`、`Forward`、混合链 | 单元测试、阻塞 | 尽可能扁平化为有序发送载荷。 |
| `Face` | 不支持 | 未实现通用 QQ 官方表情映射。 |

## 验证记录

测试日期：2026-06-02

端点/模拟器：`dev.rockchin.top`，具有真实 QQ 官方 WebSocket 机器人
（`qqofficial-omni`，Bot UUID `80a5560b-52b1-40e7-b7d6-4a2341eb4780`），
LangBot 从 `/home/wgc/LangBotxg/LangBotEbaTest` 运行。

观测证据：

- QQ 官方 WebSocket 机器人使用 `enable-webhook=false` 启用。
- 真实用户消息到达 LangBot 并进入标准流水线路径。
- 响应路径在模型层停止，`deepseek-v3` 返回 `model_not_found`；
  这是模型/Provider 配置问题，而非适配器转换失败。
- `qq-webhook.langbot.dev` 临时通过 Caddy 路由至 `127.0.0.1:5301` 供 Webhook 检查，
  但观测到的 EBA 机器人使用 WebSocket 模式。

独立 Runtime 命令：

```bash
cd LangBot/sdk
uv run python -m langbot_plugin.cli.__init__ rt --debug-only --ws-control-port 5400 --ws-debug-port 5401 --skip-deps-check
```

探针插件：有实时凭据时使用 `data/plugins/LangBot__EBAEventProbe`。

适配器实时探针：

```bash
uv run python -m py_compile tests/e2e/live_qqofficial_eba_probe.py
QQOFFICIAL_APPID=... QQOFFICIAL_SECRET=... QQOFFICIAL_TOKEN=... uv run python tests/e2e/live_qqofficial_eba_probe.py
```

Webhook 模式探针：

```bash
QQOFFICIAL_APPID=... QQOFFICIAL_SECRET=... QQOFFICIAL_TOKEN=... uv run python tests/e2e/live_qqofficial_eba_probe.py --webhook --host 0.0.0.0 --port 5312
```

证据 JSONL 路径：直接适配器实时探针使用 `data/temp/qqofficial_eba_probe.jsonl`；
插件 E2E 证据应使用 `data/temp/qqofficial_eba_plugin_probe.jsonl`。

破坏性操作：未实现。

阻塞项：

- `plugin-e2e-ui`：独立探针插件 JSONL 证据仍待补充；
  观测到的实时运行到达 LangBot Core/流水线，但未由 EBA 探针插件记录。
- `plugin-e2e-outbound`：等待配置可用模型/Provider 后，在 QQ 客户端可见地验证插件
  `send_message`/`reply_message` 输出。
- 入站非文本媒体和平台生命周期事件需要端点证据才能标记完成。

## 活动隔离（2026-12-03）

每条入站消息只有一个锚定通知，共享传输序号分配。
已覆盖 C2C/群组/频道/DM、纯文本/Markdown、并发及失败通知、C2C 流式完成。

证据：`tests/unit_tests/platform/test_remaining_activity_delivery.py` 中的 Linux 单元/传输测试，
包括 MessagePolicyRuntime 投递。此变更未发送真实平台 UI 消息；
独立 Plugin Runtime 验收仍未验证。

协议参考：[QQ 官方发送消息契约](https://github.com/tencent-connect/bot-docs/blob/main/docs/develop/api-v2/server-inter/message/send-receive/send.md)。
单通知限制是 LangBot 策略，不是声称平台剩余额度无限。
