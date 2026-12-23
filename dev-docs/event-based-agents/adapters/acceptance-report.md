# EBA 适配器验收报告

日期：2026 年 5 月 10 日

范围：

- `telegram-omni`
- `discord-omni`
- `aiocqhttp-omni`
- `dingtalk-omni`
- `lark-omni`
- `wecom-omni`
- `wecombot-omni`
- `wecomcs-omni`
- `officialaccount-omni`
- `qqofficial-omni`
- `slack-omni`

本报告遵循 `acceptance-checklist.md`。证据等级有意严格划分：

- `plugin-e2e-ui`：真实平台或模拟器 UI 事件到达 LangBot、独立运行时和 `EBAEventProbe`。
- `plugin-e2e-protocol`：真实适配器端点事件到达 LangBot、独立运行时和 `EBAEventProbe`，但事件通过平台协议边界注入，而非 UI 发送。
- `plugin-e2e-outbound`：插件调用 SDK API，生成的机器人消息在平台上可见。
- `unit`：仅模拟转换器/API 覆盖。
- `blocked`：未完成，因为平台/模拟器/客户端无法触发，或没有安全的一次性测试资源。
- `not-supported`：平台无等价能力。

## 摘要

| 适配器 | 状态 | 如实验收摘要 |
|---------|--------|---------------------------|
| Telegram | EBA 部分验收 | 真实 Telegram UI 覆盖私聊文本、群组提及文本、机器人邀请、入站私聊图片/文件、出站组件扫描、安全 SDK API 和安全 Telegram 平台 API。最新插件运行中，真实 UI 入站语音/引用未完成。 |
| Discord | EBA 部分验收 | 真实 Discord UI 覆盖群组文本、出站图片/文件/引用/提及组件、安全 SDK API 和安全 Discord 平台 API。真实 UI 入站附件/图片/文件/回复/提及未完成。后续 UI 重试因 Discord 客户端持续禁用发送按钮而阻塞。 |
| OneBot v11 / aiocqhttp | EBA 部分验收 | Matcha UI 覆盖真实群组文本和受支持的出站组件/API。多组件入站 `Source/Plain/At/Face/Image/Voice/File/Quote` 通过真实 OneBot 反向 WebSocket 适配器端点验证，但非通过 Matcha UI 上传/发送。Matcha 阻塞文件发送和合并转发 API。 |
| DingTalk | EBA 部分验收 | 真实钉钉 UI 覆盖私聊文本、以文本形式入站的 emoji、私聊入站图片/文件、出站图片/文件/引用/提及备用组件、安全 SDK API 和安全钉钉平台 API。真实 UI 入站语音/引用及群组触发未完成。 |
| Lark / Feishu | EBA 部分验收 | EBA 适配器结构、自建/商店应用配置、WebSocket/Webhook 模式处理、转换器、通用 API、平台 API 及单元测试均已就位。一条真实 LangBot 组织 WebSocket 私聊文本事件到达 `EBAEventProbe`；出站组件扫描结果在飞书可见。最新真实 UI 图片/文件发送未到达本地插件证据，媒体接收仍阻塞。 |
| WeCom | EBA 部分验收 | 普通企业微信应用消息适配器已拆分至 EBA 目录，含清单、转换器、API mixin、平台 API 映射及单元测试。私聊文本通过独立运行时及真实企业微信客户端到达 `EBAEventProbe`；安全插件 API 通过。真实入站媒体及更广泛事件覆盖仍待完成。 |
| WeComBot | EBA 部分验收 | 企业微信 AI Bot 已拆分至 EBA 目录，含 WebSocket 长连接模式和可选 Webhook 模式、EBA 消息/反馈/平台特定转换、基于缓存的通用 API、平台 API 映射、单元测试及直接真实探测。私聊文本、出站组件扫描、安全通用 API 和全部声明的 WeComBot 平台 API 到达 `EBAEventProbe`；群组、真实入站媒体及反馈回调证据仍待完成。 |
| WeCom Customer Service | EBA 部分验收 | 企业微信客服已拆分至 EBA 目录，含清单、转换器、API mixin、平台 API 映射、单元测试、文档及直接真实探测框架。真实微信客户侧 UI 文本到达 `EBAEventProbe`；插件出站文本/图片及安全缓存型通用 API 通过。入站媒体及平台特定 API 的真实覆盖仍待完成；后续备用文本发送被企业微信 `95001 send msg count limit` 阻塞。 |
| Official Account | EBA 部分验收 | 微信公众号已拆分至 EBA 目录，含清单、转换器、安全缓存型 API、平台 API 映射、单元测试及直接真实探测框架。真实微信公众号 UI 私聊文本到达 `EBAEventProbe`；安全缓存型通用 API 及声明的平台 API 通过。不支持主动出站 `send_message`，因为回复必须绑定至入站 Webhook 窗口；入站图片/语音真实 UI 证据仍待完成。 |
| QQ Official API | EBA 部分验收 | QQ 官方 API 已拆分至 EBA 目录，含清单、转换器、安全缓存型 API、平台 API 映射、单元测试、文档及直接真实探测框架。真实 WebSocket 模式 QQ 官方机器人到达 `dev.rockchin.top` 上的 LangBot 流水线；回复/出站证据因测试模型服务商对 `deepseek-v3` 返回 `model_not_found` 而阻塞。 |
| Slack | EBA 部分验收 | Slack 已拆分至 EBA 目录，含清单、转换器、安全缓存型 API、平台 API 映射、单元测试、文档及直接真实探测框架。真实 Slack 私聊文本到达 `EBAEventProbe`；安全通用 API、出站组件备用扫描及声明的 Slack 平台 API 通过。频道提及及真实入站媒体证据仍待完成。 |

Telegram 和钉钉现已在插件 JSONL 中拥有真实用户侧 UI 图片/文件上传证据。Discord 和 aiocqhttp 尚无真实 UI 入站图片/文件证据。

## 证据文件

| 适配器 | 端点 | 证据 |
|---------|----------|----------|
| Telegram 私聊 | Telegram Lite，`@rockchinq_bot` 私聊 | `data/temp/telegram-plugin-e2e-rerun.jsonl` |
| Telegram 私聊媒体 | Telegram Lite，`@rockchinq_bot` 私聊 | `data/temp/telegram-plugin-e2e-media-ui.jsonl` |
| Telegram 群组 | Telegram Lite，`Rock'sBotGroup` | `data/temp/telegram-plugin-e2e-group.jsonl` |
| Discord | Discord 客户端，LangBot 服务器，`#debugging` | `data/temp/discord-plugin-e2e-20260510-final.jsonl` |
| aiocqhttp UI | 本地 Matcha，群组 `test group` | `data/temp/aiocqhttp-plugin-e2e-20260510-multiformat.jsonl` |
| aiocqhttp 协议 | OneBot 反向 WebSocket 端点 `127.0.0.1:2280/ws` | `data/temp/aiocqhttp-plugin-e2e-20260510-multiformat.jsonl` |
| DingTalk | 钉钉 Mac，`LangBot Team` 组织私聊 | `data/temp/dingtalk-plugin-e2e-20260510-rerun.jsonl` |
| DingTalk 私聊媒体 | 钉钉 Mac，`LangBot Team` 组织私聊 | `data/temp/dingtalk-plugin-e2e-media-ui.jsonl` |
| Lark / Feishu 单元测试 | 本地模拟飞书 SDK/客户端路径 | `tests/unit_tests/platform/test_lark_eba_adapter.py` |
| Lark / Feishu 部分真实测试 | 飞书 Mac，LangBot 组织 `LangBotDev` 私聊 | `data/temp/lark-plugin-e2e-ws.jsonl` |
| 企业微信客服 | 微信客户侧 UI，`dev.rockchin.top` 上的 `客服消息 -> 浪波智能客服` | `/home/wgc/LangBotxg/LangBotEbaTest/data/temp/wecomcs_eba_plugin_probe.jsonl` |
| 微信公众号 | 微信桌面客户端，`dev.rockchin.top` 上已关注的公众号 | `/home/wgc/LangBotxg/LangBotEbaTest/data/temp/officialaccount_eba_plugin_probe.jsonl` |
| QQ 官方 API 单元测试 | 本地模拟 QQ 官方客户端路径 | `tests/unit_tests/platform/test_qqofficial_eba_adapter.py` |
| Slack 单元测试 | 本地模拟 Slack 客户端路径 | `tests/unit_tests/platform/test_slack_eba_adapter.py` |
| Slack 私聊 | `dev.rockchin.top` 上的 Slack 工作区私聊 | `/home/wgc/LangBotxg/LangBotEbaTest/data/temp/slack_eba_plugin_probe.jsonl` |

所有插件运行均使用 SDK 独立运行时端口 `5400/5401`、LangBot `--standalone-runtime`，以及位于 `langbot-plugin-demo/EBAEventProbe` 的真实插件。

## 统一形态验证

四个适配器均在 LangBot Core/插件逻辑处理事件前向插件投递通用 SDK 实体。

| 要求 | Telegram | Discord | aiocqhttp | DingTalk | Lark / Feishu |
|-------------|----------|---------|-----------|----------|---------------|
| 填充 `bot_uuid` | plugin-e2e | plugin-e2e | plugin-e2e | plugin-e2e | 真实 plugin-e2e 待完成 |
| 填充 `adapter_name` | `telegram` | `discord` | `aiocqhttp` | `dingtalk` | 当前单元测试/代码为 `lark-omni`；命名修复前较旧的真实文本证据记录为 `lark` |
| 投递通用 `MessageChain` | `Plain`、群组 `At + Plain`、私聊 `Image`、私聊 `File` | `Source + Plain` | UI `Source + Plain`；协议 `Source + Plain + At + Face + Image + Voice + File + Quote + Plain` | `Source + Plain`、私聊 `Source + Image`、私聊 `Source + File` | 真实私聊 `Source + Plain`；单元测试 `Source + Plain + At/Image/File`；最新真实图片/文件阻塞 |
| 通用用户/群组实体 | plugin-e2e | plugin-e2e | plugin-e2e | plugin-e2e 私聊用户；群组未完成 | 真实私聊用户；单元测试私聊/群组 |
| 原始原生对象隔离 | 原始数据留在 `source_platform_object` | 原始数据留在 `source_platform_object` | 原始数据留在 `source_platform_object` | 原始数据留在 `source_platform_object` | 原始数据留在 `source_platform_object` |

## 消息接收组件

| 组件 | Telegram | Discord | aiocqhttp | DingTalk | Lark / Feishu |
|-----------|----------|---------|-----------|----------|---------------|
| `Source` | 设计缺口：事件有消息 ID，但链省略 `Source` | plugin-e2e-ui | plugin-e2e-ui/protocol | plugin-e2e-ui | plugin-e2e-ui 私聊文本 |
| `Plain` | plugin-e2e-ui 私聊/群组 | plugin-e2e-ui | plugin-e2e-ui/protocol | plugin-e2e-ui | plugin-e2e-ui 私聊文本 |
| `At` | plugin-e2e-ui 群组提及 | unit；最新运行未完成真实 UI 提及 | plugin-e2e-protocol；unit | unit；群组触发未完成 | unit；群组触发未完成 |
| `AtAll` | not-supported | 仅 unit | 仅 unit | 仅 unit/发送回退 | 仅 unit |
| `Image` | plugin-e2e-ui 私聊 | 转换器/unit；真实 UI 附件未完成 | plugin-e2e-protocol，非 Matcha UI | plugin-e2e-ui 私聊 | unit；真实 UI 图片已发送，但插件证据未观测到 |
| `Voice` | 转换器/unit；真实 UI 入站未完成 | 不支持原生语音；音频是附件/文件 | plugin-e2e-protocol，非 Matcha UI | 转换器/unit；真实 UI 入站未完成 | unit；真实 UI 入站未完成 |
| `File` | plugin-e2e-ui 私聊 | 转换器/unit；真实 UI 附件未完成 | plugin-e2e-protocol，非 Matcha UI | plugin-e2e-ui 私聊 | unit；真实 UI 文件已发送，但插件证据未观测到 |
| `Quote` | 转换器/unit；真实 UI 回复未完成 | unit；真实 UI 回复未完成 | plugin-e2e-protocol | 转换器/unit；真实 UI 引用未完成 | unit/基于 API 的引用查询；真实 UI 引用未完成 |
| `Face` | 不支持通用 `Face` | 不支持通用 `Face` | plugin-e2e-protocol | UI emoji 转为 `Plain`（`[smile]` 文本），而非 `Face` | 不支持通用 `Face` |
| `Forward` | 不支持入站 | 不支持入站 | unit；Matcha 转发 UI/动作阻塞 | 不支持入站 | 不支持入站 |
| 混合链 | 群组 `At + Plain`；媒体作为独立消息测试 | 入站未完成 | plugin-e2e-protocol | 媒体作为独立消息测试；混合入站未完成 | 仅 unit |

## 消息发送组件

| 组件 | Telegram | Discord | aiocqhttp | DingTalk | Lark / Feishu |
|-----------|----------|---------|-----------|----------|---------------|
| `Plain` | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound |
| `At` | plugin-e2e-outbound 等价 | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound 回退/等价 | plugin-e2e-outbound |
| `AtAll` | plugin-e2e-outbound 回退 | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound 回退 | unit；群组真实测试未完成 |
| `Image` | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound |
| `Voice` | 当前发送转换器不支持 | 不支持原生语音 | 转换器路径；未在 Matcha UI 完成 | 依钉钉媒体支持情况回退为文件/文本 | 转换器路径；真实测试未完成 |
| `File` | plugin-e2e-outbound | plugin-e2e-outbound | Matcha 端点错误导致阻塞 | plugin-e2e-outbound | plugin-e2e-outbound |
| `Quote` | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound 回退 | plugin-e2e-outbound 回退 |
| `Face` | not-supported | not-supported | 在混合链中尝试 plugin-e2e-outbound | 回退文本 | not-supported |
| `Forward` | 展平回退 | 展平回退 | Matcha 不支持动作导致阻塞 | 展平回退 | plugin-e2e-outbound 展平回退 |
| 混合链 | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound，阻塞的文件/转发除外 | plugin-e2e-outbound | plugin-e2e-outbound |

## 事件验收

| 事件类别 | Telegram | Discord | aiocqhttp | DingTalk |
|----------------|----------|---------|-----------|----------|
| `message.received` | plugin-e2e-ui | plugin-e2e-ui | plugin-e2e-ui 与 plugin-e2e-protocol | plugin-e2e-ui 私聊 |
| `message.edited` | 已实现/unit，非 plugin-e2e-ui | 仅历史/直接测试，非最新 plugin-e2e | unit | 未声明 |
| `message.deleted` | 已实现/unit，非 plugin-e2e-ui | 仅历史/直接测试，非最新 plugin-e2e | unit | 未声明 |
| `message.reaction` | 已实现/unit，非 plugin-e2e-ui | 仅历史/直接测试，非最新 plugin-e2e | 标准 OneBot 消息路径不支持 | 未声明 |
| 成员加入/离开/封禁 | 已实现/unit 或因无一次性用户而阻塞 | 因无一次性用户而阻塞 | unit；Matcha 测试资源不可用 | 未声明 |
| 机器人受邀/移除 | Telegram 邀请 plugin-e2e-ui；移除阻塞 | 邀请有历史/插件系列证据；移除阻塞 | unit；Matcha 测试资源不可用 | 未声明 |
| 请求/好友事件 | 不适用 | 不适用 | unit；Matcha 测试资源不可用 | 未声明 |
| `platform.specific` | 已实现；非最新 plugin-e2e | 非最新 plugin-e2e | 观测到适配器生命周期；插件重点为消息路径 | 已声明作为回退；UI 运行未复现 |

## 通用 API 验收

| API 领域 | Telegram | Discord | aiocqhttp | DingTalk |
|----------|----------|---------|-----------|----------|
| 发送/回复 | plugin-e2e-outbound | plugin-e2e-outbound | plugin-e2e-outbound，存在 Matcha 文件/转发缺口 | plugin-e2e-outbound |
| 编辑/删除 | 历史/直接测试或 unit；未重复破坏性/当前 UI 测试 | 历史/直接测试；未重复破坏性/当前 UI 测试 | unit/破坏性测试阻塞 | 未声明或阻塞 |
| 消息查询 | not-supported | not-supported | plugin-e2e | 可用时基于入站缓存；有限真实覆盖 |
| 群组信息/成员信息 | plugin-e2e 安全子集 | plugin-e2e 安全子集 | plugin-e2e 安全子集 | 仅私聊路径；群组未完成 |
| 用户/好友信息 | 平台允许时 plugin-e2e | 平台允许时 plugin-e2e | plugin-e2e | plugin-e2e 私聊用户 |
| 管理/离开 | 因无安全一次性目标而阻塞 | 因无安全一次性目标而阻塞 | 因无安全一次性目标而阻塞 | 阻塞/未声明 |
| `get_file_url` | 已实现；最新入站 `File` 在插件证据中带有可下载文件数据 | 附件 URL 透传；入站附件未完成 | 不可移植/依赖端点 | 通过钉钉媒体 API 实现；最新入站 `File` 携带平台文件 URL |
| `call_platform_api` | plugin-e2e 安全动作 | plugin-e2e 安全动作 | plugin-e2e 安全动作，已记录 Matcha 缺口 | plugin-e2e 安全 `check_access_token` |

## 平台特定 API 验收

| 适配器 | plugin-e2e 已验证 | 阻塞或未复现 |
|---------|---------------------|---------------------------|
| Telegram | 安全的聊天/管理员/成员计数/聊天动作 | 改变状态的动作及仅回调动作未重复 |
| Discord | 安全的频道/服务器/角色/输入状态动作 | 最新插件运行未重复改变状态的置顶/回应/邀请动作；入站附件路径未完成 |
| aiocqhttp | 安全 OneBot 动作，例如状态/版本/能否发送检查 | Matcha 不支持 `get_group_honor_info`；管理员/名片/头衔/封禁/录音/文件/转发需要更好的端点测试资源 |
| DingTalk | `check_access_token`；真实入站文件在通用 `File` 组件中产生文件 URL | 单独的媒体下载重放 API 及群组动作需要可用的后续测试资源 |

## SDK API 验收

`EBAEventProbe` 实际执行了以下独立运行时路径：

- 机器人发现及机器人信息查询
- 发送消息
- 启用时的组件扫描
- 启用时的平台 API 扫描
- 插件存储
- Workspace 存储
- 插件/命令/工具/知识库列表 API

当扫描完成且仅存在预期的不支持/阻塞项目时，探测日志设置 `ok=true`。单次调用详情保存在 JSONL 证据文件中。

## 残余风险与必要后续工作

- Discord 仍需要真实 UI 入站图片/文件上传证据，才可称为媒体验收完成。
- aiocqhttp 仅在 OneBot 反向 WebSocket 边界拥有丰富的入站组件证据；Matcha UI 未提供图片/文件上传覆盖。
- 钉钉群组触发仍未完成；当前证据仅为私聊。
- Lark / Feishu 需要干净的后续真实测试：最新 LangBot 组织 WebSocket 运行已连接，但循环调度修复后通过 UI 发送的文本/图片/文件未追加插件事件。
- 2026 年 5 月 10 日的 Discord UI 重试因输入文本后客户端仍禁用发送按钮而阻塞。
- 在一次性用户/群组可用前，有意阻塞破坏性管理与离开 API。

## 结论

已实现迁移适配器的 EBA 转换路径，并得到部分验证。Telegram 和钉钉现已拥有真实 UI 私聊图片/文件入站证据。Discord、aiocqhttp 与 Lark / Feishu 仍存在明确的 UI 级媒体缺口，因此整套适配器仍是部分验收，而不是生产级完整媒体验收。
