# 微信公众号 EBA 适配器

适配器目录：`src/langbot/pkg/platform/adapters/officialaccount/`

Manifest 名称：`officialaccount-omni`

状态：部分迁移。已有单元/API 形状覆盖，并已针对 `dev.rockchin.top` 公众号夹具验证私聊文本
`plugin-e2e-ui` 及安全 API 证据。出站 `send_message` 在 `Mode=auto` 下使用客服消息 API；
其他模式抛出 `NotSupportedError`。

## 配置

| 字段 | 必填 | 备注 |
| --- | --- | --- |
| `webhook_url` | 否 | 由 LangBot 生成并复制至公众号回调设置。 |
| `token` | 是 | 微信回调令牌。 |
| `EncodingAESKey` | 是 | 微信消息加密密钥。 |
| `AppID` | 是 | 公众号应用 ID。 |
| `AppSecret` | 是 | 公众号应用密钥。 |
| `Mode` | 是 | `drop` 等待在回调内回复；`passive` 将答案排队以供用户下一条消息获取；`auto` 为 `reply_message` 尝试客服投递，受限时回退到下一条消息获取。仅 `auto` 支持 `send_message`。 |
| `LoadingMessage` | 否 | 用于 `passive` 和 `auto` 模式中的下一条消息获取。 |
| `api_base_url` | 否 | 代理部署的可选 API 基础 URL。 |

## 事件

| 事件 | 证据 | 备注 |
| --- | --- | --- |
| `message.received` | plugin-e2e-ui、单元测试 | 已通过 `dev.rockchin.top` 上的微信公众号验证文本 UI 消息；图片及语音 Webhook 载荷由单元测试覆盖。 |
| `platform.specific` | 单元测试 | 关注/取消关注/菜单等原生事件作为结构化 `PlatformSpecificEvent` 发出。 |

## 通用 API

| API | 证据 | 备注 |
| --- | --- | --- |
| `reply_message` | 单元测试 | 通过入站 Webhook 源事件将文本排队/被动返回。 |
| `get_message` | plugin-e2e-ui、单元测试 | 由 `EBAEventProbe` 平台 API 遍历获取缓存入站消息。 |
| `get_user_info` | plugin-e2e-ui、单元测试 | 由 `EBAEventProbe` 平台 API 遍历获取缓存入站发送者。 |
| `get_friend_list` | plugin-e2e-ui、单元测试 | 由 `EBAEventProbe` 平台 API 遍历获取缓存入站发送者列表。 |
| `call_platform_api` | plugin-e2e-ui、单元测试 | 通过 `get_mode` 及 `get_cached_response_status` 验证安全诊断操作。 |
| `send_message` | 单元测试 | 在 `auto` 模式下，通过客服 API 向用户 OpenID 发送非空 `Plain` 文本。接受 `person`、`friend` 或 `private` 目标；其他模式或目标类型抛出 `NotSupportedError`。 |

<a id="customer-service-sends"></a>

### 客服发送

`send_message` 需要客服 API 权限及 48 小时回复窗口内符合条件的用户交互。
微信强制执行权限、窗口、额度及关注状态。
与 `reply_message` 不同，被拒绝的 `send_message` 不会排队供用户下一条消息获取。

非零 API 结果抛出 `OfficialAccountSendError`，原始代码可通过 `errcode` 获取：

| errcode | 含义 |
| --- | --- |
| `48001` | 客服 API 权限被拒绝。 |
| `45015` | 48 小时客服回复窗口已过期。 |
| `45047` | 超出客服消息额度。 |
| `43004` | 用户未关注公众号。 |

其他非零代码也抛出 `OfficialAccountSendError`。
传输故障抛出 `RuntimeError`，不暴露请求凭据。
空文本及非 `Plain` 组件在投递前抛出 `ValueError`。
成功发送返回 `MessageResult(raw={"errcode": 0})`；该 API 不提供 `message_id`。

## 平台 API

| 操作 | 证据 | 备注 |
| --- | --- | --- |
| `get_mode` | plugin-e2e-ui、单元测试 | 实时探针返回 `{"mode": "drop", "longer_response": false}`。 |
| `get_cached_response_status` | plugin-e2e-ui、单元测试 | 实时探针返回 `{"pending": false}`。 |
| `menu.get` | 单元测试 | 返回 `{"saved": <custom_menu>, "published": <menu/get menu or null>}`；`46003`（无菜单）映射为 `null`。 |
| `menu.import_console` | 单元测试 | 读取 `get_current_selfmenu_info`，包括启用消息推送后微信禁用的网页控制台菜单，并转换为 `custom_menu` 模型。素材按钮（news/img/voice/video）变为 `unsupported` 并附警告。 |
| `menu.publish` | 单元测试 | 无参数时发布已保存的 `custom_menu`；带 `menu` 时发布原始微信 `menu/create` 正文。验证错误在调用微信前抛出 `MenuValidationError`（`ValueError`）。 |
| `menu.delete` | 单元测试 | 调用 `menu/delete`。 |

### 自定义菜单

WebUI 菜单标签页将菜单存储在机器人的 `adapter_config.custom_menu` 中，
通过仅账户可用的 Workspace 操作 `bot.platform_api.call`（`POST /api/v1/platform/bots/<uuid>/platform-api`）
调用上述操作；该操作仅接受适配器 Manifest 声明的操作并要求机器人运行中。
微信 API 故障抛出 `OfficialAccountAPIError`，以 `platform_api_error` 暴露，
包含 `{errcode, errmsg}` 详情。

按钮类型映射至微信如下：`view` 和 `miniprogram` 透传；
`reply` 和 `ai` 变为 `click` 按钮，键为 `lb:r:<id>` / `lb:a:<id>`
（文本保留在 LangBot 中，因此不受微信 128 字节键限制）；
`event` 变为带用户键的 `click` 按钮，该键不得以 `lb:` 开头。

- `reply` 点击在每种模式中均在微信回调内回复，不作为事件分派。
- `ai` 点击以配置的文本改写为文本 `message.received` 事件，
  因此流水线（仅绑定 `message.*`）和 Agent 将其视为输入消息进行回答。
- `event` 点击保持为 `platform.specific`（`officialaccount.CLICK`）；
  使用基于 `data.EventKey` 的绑定过滤器进行路由。

菜单调用与客服发送共享适配器的 `access_token` 缓存，因此两条路径不会使彼此令牌失效。

## 组件

| 接收组件 | 证据 | 备注 |
| --- | --- | --- |
| `Source` | plugin-e2e-ui、单元测试 | 使用 `MsgId` 和 `CreateTime`；实时 UI 文本消息包含 `Source`。 |
| `Plain` | plugin-e2e-ui、单元测试 | 实时 UI 文本消息映射至 `Plain`。 |
| `Image` | 单元测试 | `PicUrl` 及 `MediaId` 映射至通用 `Image`。 |
| `Voice` | 单元测试 | `MediaId` 映射至通用 `Voice`。 |
| `Unknown` | 单元测试 | 不支持的消息/事件类型不会导致崩溃。 |
| `At`、`AtAll`、`File`、`Quote`、`Face`、`Forward`、混合链 | 不支持 | 当前 SDK 使用的微信公众号入站 Webhook 载荷未以通用结构化组件暴露这些项。 |

| 发送组件 | 证据 | 备注 |
| --- | --- | --- |
| `Plain` | 单元测试 | 作为 Webhook 回复文本或 `auto` 模式中的客服文本发送。多个 `Plain` 组件拼接。 |
| `Image`、`Voice`、`File`、`Quote`、`At`、`AtAll`、`Face`、`Forward`、混合链 | 不支持 | `send_message` 拒绝非文本组件；回复路径将其降级为可读占位符，且不将其声明为支持的出站组件。 |

## 验证记录

测试日期：2026-05-28

端点/模拟器：`dev.rockchin.top`，使用微信桌面客户端及真实已关注公众号会话。
运行中的 EBA 测试栈使用 SDK 独立 Runtime 端口 `5400/5401`、
来自 `/home/wgc/LangBotxg/LangBotEbaTest` 的 LangBot 及 `EBAEventProbe`。

已验证 UI 消息：`EBA officialaccount single probe 2026-05-28 16:53`

观测的事件/API 证据：

- `MessageReceived`：`bot_uuid=d7c46880-a9f8-431a-9172-5d3e0d663dbc`、
  `adapter_name=officialaccount-omni`、`chat_type=private`、`chat_id=ovH9L7OW6hNpWZWvp_NMmypVh26w`、
  `message_chain=[Source, Plain]`。
- 通过探针平台遍历的通用安全 API：`get_message`、`get_user_info`、`get_friend_list`。
- 通过 `call_platform_api` 的平台 API：`get_mode`、`get_cached_response_status`。
- 此 `drop` 模式探针未验证客服 `send_message`；
  该路径由 `tests/unit_tests/platform/test_officialaccount_send_message.py` 中的模拟单元测试覆盖。

独立 Runtime 命令：

```bash
cd LangBot/sdk
uv run python -m langbot_plugin.cli.__init__ rt --debug-only --ws-control-port 5400 --ws-debug-port 5401 --skip-deps-check
```

探针插件：有实时凭据时使用 `data/plugins/LangBot__EBAEventProbe`。

适配器实时探针：

```bash
uv run python -m py_compile tests/e2e/live_officialaccount_eba_probe.py
OFFICIALACCOUNT_TOKEN=... OFFICIALACCOUNT_ENCODING_AES_KEY=... OFFICIALACCOUNT_APP_SECRET=... OFFICIALACCOUNT_APP_ID=... uv run python tests/e2e/live_officialaccount_eba_probe.py
```

证据 JSONL 路径：插件 E2E 使用 `/home/wgc/LangBotxg/LangBotEbaTest/data/temp/officialaccount_eba_plugin_probe.jsonl`，
直接适配器实时探针使用 `data/temp/officialaccount_eba_probe.jsonl`。

破坏性操作：无。

阻塞项：

- `plugin-e2e-outbound`：此适配器不支持主动 `send_message`；
  公众号响应必须通过入站 Webhook 回复窗口产生。
- 入站图片和语音的实时 UI 证据仍待补充；Webhook 转换由单元测试覆盖。

## 活动进度隔离

仅 Host 使用的 `reply_progress` 钩子不是插件可调用的平台 API。
在 auto 模式下，它使用已有严格客服发送 API，绝不调用 `set_message`。
Drop/passive 模式明确跳过进度投递。
每用户/消息的尝试有界（两次，间隔五秒）；一次失败停止后续尝试，最终回复回退保持不变。
覆盖：`tests/unit_tests/platform/test_activity_delivery_isolation.py`（单元/策略边界）。
此变更的真实账户投递尚未验证。
