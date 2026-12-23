---
name: langbot-eba-adapter-dev
description: 为 Event-Based Agents 架构构建、重构和测试 LangBot 平台适配器。添加或迁移 Telegram、Discord 等消息平台适配器至 EBA 适配器布局、验证统一事件/消息转换、编写真实适配器探测，或使用独立插件运行时与 Computer Use 进行端到端平台测试时使用。
---

# LangBot EBA 适配器开发

在 Event-Based Agents 架构下实现或审查 LangBot 平台适配器时使用此技能。

通过 `langbot-mcp-ops` 技能操作实际运行的实例。全仓库适配器规则见根目录 `AGENTS.md` 的“Platform Adapters”。

## 核心规则

不要让平台原生事件或消息形态泄漏至 LangBot 通用路径。每个适配器必须在派发前将入站 SDK 对象转换为统一的 EBA 实体：

- 事件：`langbot_plugin.api.entities.builtin.platform.events`
- 消息链：`langbot_plugin.api.entities.builtin.platform.message.MessageChain`
- 用户/群组/成员：`langbot_plugin.api.entities.builtin.platform.entities`
- 原始平台对象仅可保留在 `source_platform_object` 中，用于调试或平台特定的特殊访问路径。

## 与标准定义对齐

标准事件：`dev-docs/event-based-agents/01-event-system.md`。标准实体和 API：`02-platform-api.md`。两者均包含各平台支持矩阵。

1. 对每个原生事件或操作，先查找语义相同的标准事件/API，即使平台的命名或负载不同。映射到该标准定义；仅在无标准等价项时使用 `PlatformSpecificEvent` / `call_platform_api`。
2. 优先扩展现有标准消息或 API（例如 Slack 线程使用标准消息 API），而不是新增动作。
3. 仅在多个平台共有的能力需要时新增标准事件/API。作为一项整体变更：SDK 实体/事件、`01`/`02` 中的矩阵、全部受影响适配器、`docs/*/plugin/dev/apis/platform.mdx` 及暴露该能力的 ExecutionAPI/Workspace API 使用方。
4. 保持 `manifest.yaml`（`supported_events`、`supported_apis.required` / `optional`、`platform_specific_apis`）与实际实现及测试完全一致。

## 从这里开始

1. 阅读 `LangBot/dev-docs/event-based-agents/` 中的 EBA 设计文档，至少阅读 `01-event-system.md` 和 `02-platform-api.md`。
2. 编写或验证代码前阅读架构级验收清单：
   - `LangBot/dev-docs/event-based-agents/adapters/acceptance-checklist.md`
3. 编写代码前阅读当前参考适配器。优先 Telegram：
   - `LangBot/src/langbot/pkg/platform/adapters/telegram/`
   - `LangBot/dev-docs/event-based-agents/adapters/telegram.md`
4. 阅读目标平台的旧版源适配器：
   - `LangBot/src/langbot/pkg/platform/sources/<platform>.py`
   - `LangBot/src/langbot/pkg/platform/sources/<platform>.yaml`
5. 检查 `LangBot/sdk/src/langbot_plugin/api/entities/builtin/platform/` 中的 SDK 实体定义。
6. 不要先假定 API，先搜索。平台 SDK 经常变化。

## 适配器布局

每个适配器创建一个目录：

```text
LangBot/src/langbot/pkg/platform/adapters/<platform>/
├── __init__.py
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
├── types.py
└── <platform>.svg
```

仅当平台有真实的领域特定能力时，才添加 `voice.py` 等可选辅助模块。

确保 `pyproject.toml` 中的软件包数据包含适配器资源：

```toml
package-data = { "langbot" = ["templates/**", "pkg/platform/sources/*", "pkg/platform/adapters/**", ...] }
```

## 实现清单

- `manifest.yaml` 声明 `metadata.name`、配置 schema、`supported_events`、`supported_apis`（`required` / `optional`）及 `platform_specific_apis`。
- `adapter.py` 创建平台客户端、订阅原生事件、在适当时过滤自身/机器人循环，调用 `event_converter.target2yiri(...)`，然后派发 EBA 事件。
- `event_converter.py` 将原生事件映射为 EBA 事件类，例如 `MessageReceivedEvent`、`MessageEditedEvent`、`MessageDeletedEvent`、`MessageReactionEvent`、`MemberJoinedEvent`、`BotInvitedToGroupEvent` 和 `PlatformSpecificEvent`。
- `message_converter.py` 将原生消息映射至 `MessageChain`，并将 `MessageChain` 转回平台发送格式。
- `api_impl.py` 实现通用 EBA API：发送、回复、编辑、删除、转发、用户/群组/成员查询、管理、上传/文件 URL、离开群组。
- `platform_api.py` 将平台特定调用保留在 `call_platform_api(action, params)` 之后。
- 不支持的通用 API 必须抛出明确的 SDK 平台错误，例如 `NotSupportedError`；不得静默空操作。
- 踢出、封禁、离开、删除或管理等破坏性 API，在真实测试中必须设置门槛并记录。

## 转换契约

无论平台如何，消息事件的通用形态都应如下：

```python
platform_events.MessageReceivedEvent(
    type="message.received",
    adapter_name="<platform>",
    message_id=<platform_message_id>,
    message_chain=platform_message.MessageChain([...]),
    sender=platform_entities.User(...),
    chat_type=platform_entities.ChatType.PRIVATE or ChatType.GROUP,
    chat_id=<conversation_or_channel_id>,
    group=platform_entities.UserGroup(...) or None,
    source_platform_object=<raw_object>,
)
```

消息内容应使用通用组件：

- `Source` 用于原始消息 ID/时间（可获取时）。
- `Plain` 用于文本。
- `At` / `AtAll` 用于提及。
- `Image`、`Voice`、`File` 用于媒体。
- `Forward` 仅在平台能够安全表达或模拟时使用。

如果平台事件无法清晰映射到通用事件，则发出 `PlatformSpecificEvent`，携带简洁的 `action` 和结构化 `data`。

## 单元测试

在 `LangBot/tests/unit_tests/platform/test_<platform>_eba_adapter.py` 下添加针对性测试。

对于共享路由或命令变更，使用[针对性测试索引](../../../tests/README.md#find-a-focused-test-for-a-change)
检查 HTTP Bot 或 OneBot 路径。使用目标平台的真实探测单独记录原生投递。

至少覆盖：

- 清单支持的事件与适配器 `supported_events()` 匹配。
- 清单支持的 API 与适配器 `supported_apis()` 匹配。
- 平台 API 映射与清单动作匹配。
- 派发器选择最具体的 EBA 监听器。
- 消息转换器尽可能对每种受支持的通用组件进行双向映射：
  - `Source`
  - `Plain`
  - `At`
  - `AtAll`
  - `Image`
  - `Voice`
  - `File`
  - `Quote`
  - `Face`
  - `Forward`
  - `Unknown`
  - 保持顺序的混合链
- 事件转换器映射消息接收/编辑/删除/回应、未缓存的原始网关事件、成员事件及机器人加入/离开事件。
- 发送/回复方法传入正确的平台 kwargs，并返回 `MessageResult`。

也运行现有参考适配器测试：

```bash
cd LangBot
uv run pytest tests/unit_tests/platform/test_<platform>_eba_adapter.py tests/unit_tests/platform/test_telegram_eba_adapter.py
uv run python -m py_compile tests/e2e/live_<platform>_eba_probe.py
git diff --check
```

## 真实测试工作流

直接适配器真实探测是有用的诊断，但不足以作为 EBA 验收证据。仅将 `tests/e2e/live_<platform>_eba_probe.py` 作为辅助工具。最终适配器记录必须区分：

- `plugin-e2e-ui`：真实 SDK 插件经过独立运行时、LangBot Core、适配器，并由真实/模拟器 UI 动作触发。可标记入站 UI 项目完成。
- `plugin-e2e-protocol`：真实 SDK 插件经过独立运行时、LangBot Core、适配器，并通过协议边界注入事件。这是有用证据，但不得宣称为 UI 覆盖。
- `plugin-e2e-outbound`：真实 SDK 插件调用 API，且机器人输出在真实/模拟器 UI 中可见。可标记发送/API 覆盖完成。
- `adapter-live`：连接真实/模拟器端点的直接适配器探测。仅作辅助。
- `unit`：模拟转换/API 形态覆盖。仅作辅助。
- `not-supported`：平台协议或 SDK 无等价能力。必须包含原因。
- `blocked`：预期能力无法验证。并非完成。

在 `LangBot/tests/e2e/live_<platform>_eba_probe.py` 中编写真实探测，应当：

1. 从环境变量或 CLI 参数读取 token/client ID。
2. 直接启动适配器。
3. 注册 EBA 监听器并将 JSONL 证据写入 `LangBot/data/temp/`。
4. 等待真实用户/平台事件，而非虚构入口。
5. 实际调用通用 API 和 `call_platform_api` 动作。
6. 在可用时观测编辑/删除/回应/成员/机器人生命周期的返回网关事件。
7. 打印摘要，包括通过、失败、跳过及观测到的事件类型。
8. 脱敏或避免打印秘密。
9. 破坏性操作须在标志控制下执行，且放到最后。

当用户要求真实平台端到端覆盖时，使用 Computer Use。在平台 UI 中实际发送消息/点击回应，或以其他方式触发真实用户侧事件；不得以单元测试替代。

对于媒体/组件验收，明确记录方向与触发来源：

- 只有人类侧的平台 UI 或模拟器 UI 向机器人发送图片/文件/语音，且插件 JSONL 记录了对应通用组件，才算真实入站媒体。
- 机器人出站媒体只证明 `send_message`/适配器发送转换，不证明入站转换。
- 协议边界注入，例如将 OneBot 事件直接发送至反向 WebSocket 适配器，是有用的证据，应标为 `plugin-e2e-protocol`，不得报告为 UI 级端到端媒体上传。
- 若 UI 无法发送或上传媒体，将该项记录为 `blocked`，并注明精确客户端/模拟器限制。

## 独立运行时 + 插件测试

验证完整 LangBot EBA 路径时，使用 SDK 独立运行时和真实测试插件进行测试。这是必须的验收路径；直接适配器调用不能证明 EBA 架构路径。

必需路径如下：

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

典型形式：

```bash
# Terminal 1, SDK (in-tree)
cd LangBot/sdk
uv run python -m langbot_plugin.cli.__init__ rt \
  --debug-only \
  --ws-control-port 5400 \
  --ws-debug-port 5401 \
  --skip-deps-check

# Terminal 2, LangBot repo root
cd LangBot
export PYTHONPATH=/absolute/path/to/LangBot/sdk/src:${PYTHONPATH:-}
uv run main.py --standalone-runtime

# Terminal 3, plugin directory
export DEBUG_RUNTIME_WS_URL=ws://127.0.0.1:5401/plugin/ws
export EBA_PROBE_LOG=/absolute/path/to/LangBot/data/temp/<platform>_eba_plugin_probe.jsonl
export EBA_PROBE_API=1
export EBA_PROBE_COMPONENT_SWEEP=1
export EBA_PROBE_PLATFORM_API=1
uv --project /absolute/path/to/LangBot/sdk run python -m langbot_plugin.cli.__init__ run
```

使用订阅所有相关 EBA 事件类、并在首次 `MessageReceived` 后运行 SDK API 调用的 EBA 探测插件。

插件证据应为 JSONL，并包含：

- 事件类及 `event.type`
- 适配器名称
- 聊天类型及聊天 ID
- 脱敏后的发送者/用户/群组 ID
- `bot_uuid` 和 `adapter_name`，证明 LangBot 在插件派发前填充了通用路由字段
- 接收到的 `message_chain` 组件列表
- API 动作名称、输入摘要、结果或错误
- 跳过项目时注明不支持或阻塞原因

完整适配器验收应启用两种探测扫描：

- `EBA_PROBE_COMPONENT_SWEEP=1` 通过 `send_message` 发送必需的出站消息组件。
- `EBA_PROBE_PLATFORM_API=1` 调用通用安全 API 及该适配器的选定 `call_platform_api` 动作。

SDK 必须支持 `plugin.call_platform_api(bot_uuid, action, params)` 才能进行平台特定验收。如果 SDK 无法从插件调用平台特定动作，即使直接适配器探测通过，也不能完整验收该适配器。

## 必需 EBA 验收覆盖

将适配器标记为已迁移之前，按照 `LangBot/dev-docs/event-based-agents/adapters/acceptance-checklist.md` 填写适配器记录。

至少覆盖以下类别：

- 通过 `plugin-e2e-ui` 进行消息接收组件测试：`Source`、`Plain`、`At`、`AtAll`、`Image`、`Voice`、`File`、`Quote`、`Face`、`Forward`、`Unknown` 及平台支持的混合链。仅有协议的接收证据必须标为 `plugin-e2e-protocol`。
- 通过 `plugin-e2e-outbound` 进行消息发送组件测试：`Plain`、`At`、`AtAll`、`Image`、`Voice`、`File`、`Quote`、`Face`、`Forward` 及平台支持的混合链。
- `manifest.yaml -> spec.supported_events` 声明的每个事件。
- `manifest.yaml -> spec.supported_apis.required` 和 `optional` 声明的每个通用 API。
- `manifest.yaml -> spec.platform_specific_apis` 声明的每个动作。
- 清单声明、旧版消息监听器回退、EBA 监听器具体程度、机器人自身消息过滤以及 `source_platform_object` 回复/调试行为的兼容性测试。

事件或 API 必须存在实现路径和验收条目，否则不得在清单中声明。如果平台或模拟器缺少某种能力，记录为 `not-supported` 或 `blocked`，而非静默省略测试。

## 常见误区

- `get_bots()` 可能返回机器人字典，而不是 UUID 字符串。探测插件应选择已启用的 dict，并将 `bot["uuid"]` 传给 `get_bot_info()` 和 `send_message()`。
- 确认探测订阅每个宣称验证的事件。缺少 `MessageDeleted` 订阅可能使正常工作的适配器看起来未被测试。
- 部分平台同时发出缓存与原始网关事件，产生删除/回应的重复证据。明确计数；除非语义不同，不将重复视为失败。
- 自身消息过滤具有平台特异性。过滤机器人产生的 `message.received` 循环，但不得意外过滤机器人自身 API 探测所需的编辑/删除事件。
- 机器人自身回应可能被过滤。测试用户添加/移除回应时，使用真实 UI 交互，或在获得许可时使用真实用户 token 路径。
- 文件上传通常作为消息附件发生。独立 `upload_file` API 可能需要返回 `NotSupportedError`。
- 真实探测不得通过命令输出、日志、文档或最终答复泄漏机器人 token。
- Discord 需要消息内容及成员的特权 intents。缺失 intents 可能看起来像转换器错误。
- Telegram Bot API 仅暴露有限的成员列表；记录能力缺口。
- 除非确实针对一次性目标成员/机器人运行过管理 API，否则不得将其标记为已验证。
- 若测试 `leave_group`，最后运行，因为测试机器人会被移出服务器/群组。
- 若启用了临时机器人或改变插件设置，真实运行后恢复本地 LangBot 数据库/测试状态。

## 文档记录

以与 Telegram 相同的风格新增或更新 `LangBot/dev-docs/event-based-agents/adapters/<platform>.md`：

- 状态及适配器目录。
- 与清单字段匹配的配置表。
- 支持的 EBA 事件列表。
- 包含支持情况与限制的通用 API 表。
- `call_platform_api` 动作列表。
- 带每个组件证据等级的接收组件表。
- 带每个组件证据等级的发送组件表。
- 带每个事件证据等级的事件表。
- 带每个 API 证据等级的通用 API 表。
- 带每个动作证据等级的平台特定 API 表。
- 真实测试记录，包含精确日期、端点/模拟器、独立运行时命令、测试插件路径/名称、JSONL 证据路径、频道/群组类型、观测到的事件、实际调用的 API、破坏性操作及跳过项目。

如实记录。将未测试或跳过的 API 及原因写入文档。当平台不能提供相同信息密度时，不得暗示完全一致。

## 结束前

- 运行单元测试并编译真实探测。
- 对平台支持的每个必需验收项运行独立运行时插件 E2E 路径。
- 运行 `git diff --check`。
- 按事件类型汇总真实 JSONL 证据。
- 停止所有长时间运行的 Runtime 和探测。
- 确认无秘密加入暂存区。
- 不干扰无关的未跟踪文件。
