# SDK 易错点及模式

经验证的 `langbot-plugin` SDK 代码易错点。权威 API 文档：`docs/en/plugin/dev/`。

## 易错点

### 1. MessageChain 为 RootModel，应直接迭代

```python
# ❌ WRONG — MessageChain has no .components attribute
for component in event.message_chain.components:

# ✅ CORRECT — MessageChain is a Pydantic RootModel, iterate directly
for component in event.message_chain:
```

### 2. Message.content 必须为 `list[ContentElement]` 或 `str`，而非单个 ContentElement

```python
from langbot_plugin.api.entities.builtin.provider import message as provider_message

# ❌ WRONG — single ContentElement
Message(role="user", content=ContentElement.from_text("hello"))

# ✅ CORRECT — list of ContentElement
Message(role="user", content=[ContentElement.from_text("hello")])

# ✅ ALSO CORRECT — plain string
Message(role="user", content="hello")
```

### 3. invoke_llm 不接受 timeout

```python
# ❌ WRONG
await self.invoke_llm(llm_model_uuid=uuid, messages=msgs, timeout=60)

# ✅ CORRECT
await self.invoke_llm(llm_model_uuid=uuid, messages=msgs)
```

### 4. invoke_llm 的 response.content 可以是字符串或列表

```python
response = await self.invoke_llm(...)
if response.content:
    if isinstance(response.content, str):
        return response.content
    elif isinstance(response.content, list):
        parts = [e.text for e in response.content if hasattr(e, "text") and e.text]
        return "\n".join(parts)
```

### 5. get_llm_models() 返回 UUID

```python
# Returns list[str] of model UUIDs
models = await self.get_llm_models()
model_uuid = models[0]  # First available model UUID
```

### 6. invoke_llm 参数为 `llm_model_uuid`，而不是 `model_uuid`

```python
# ❌ WRONG — will throw "got an unexpected keyword argument"
await self.invoke_llm(messages=msgs, model_uuid=uuid)

# ✅ CORRECT
await self.invoke_llm(messages=msgs, llm_model_uuid=uuid)
```

### 7. 仅 prevent_default() 不能阻止 LLM 回复

EventListener 处理消息时，要完全阻止默认 LLM 流水线回复，必须**同时**调用以下两项：

```python
event_context.prevent_default()    # Block default behavior
event_context.prevent_postorder()  # Block subsequent plugins/pipeline
```

仅使用 `prevent_default()` 仍允许 LLM 生成回复。

### 8. get_plugin_storage / set_plugin_storage 可能抛出 KeyError: 'owner'

这是 SDK 与 Host 的版本不匹配。将存储调用包裹在 try/except 中：

```python
try:
    data = await self.get_plugin_storage("my_key")
except Exception:
    data = None  # Fallback gracefully
```

### 9. 组件 YAML 必须具有完整结构，而非仅名称/说明

```yaml
# ❌ WRONG — will silently fail to register the component
name: translator
description:
  en_US: 'Does stuff'

# ✅ CORRECT — full component YAML
apiVersion: v1
kind: EventListener
metadata:
  name: translator
  label:
    en_US: Translator
spec:
execution:
  python:
    path: translator.py
    attr: Translator
```

### 10. get_bots() 返回机器人字典，而非 UUID

```python
# ❌ WRONG — each item is a dict; passing it as bot_uuid fails silently or errors
bot_uuid = (await self.plugin.get_bots())[0]

# ✅ CORRECT
bots = await self.plugin.get_bots()
bot_uuid = bots[0]["uuid"]
# Prefer a `bot-selector` config field and `self.get_config()["bot"]` over guessing.
```

### 11. BasePlugin 导入路径

```python
# ❌ WRONG
from langbot_plugin.api.definition.base_plugin import BasePlugin

# ✅ CORRECT
from langbot_plugin.api.definition.plugin import BasePlugin
```

## 聊天事件钩子 [#chat-event-hooks]

EventListener 可挂接的事件（从最通用到最具体）：

| 事件 | 时机 |
|---|---|
| `GroupMessageReceived` | **任意**群消息到达（触发规则之前） |
| `PersonMessageReceived` | **任意**私聊消息到达 |
| `GroupNormalMessageReceived` | 获准入的非指令群组消息，在 Chat 或 Agent 分派之前 |
| `PersonNormalMessageReceived` | 获准入的非指令私聊消息，在 Chat 或 Agent 分派之前 |
| `GroupCommandSent` | 群消息匹配为指令 |
| `PersonCommandSent` | 私聊消息匹配为指令 |
| `NormalMessageResponded` | Chat 或 Agent 回复；流式内容只能观察 |
| `PromptPreProcessing` | Chat 构建模型上下文；Agent 路由不触发 |

在机器人入口，Host 预选路由以解析策略及已启用插件。
`*MessageReceived` 在准入前对每条原始消息触发一次，即使是指令或被丢弃路由也一样。
匹配的系统指令优先于同名插件指令。指令在路由分派前运行，准入后触发 `*CommandSent`。
只有获准入的非指令消息到达 `*NormalMessageReceived`。

## EventContext API

```python
@self.handler(events.GroupMessageReceived)
async def on_msg(event_context: context.EventContext):
    event = event_context.event
    event.launcher_id    # Group ID
    event.sender_id      # Sender ID
    event.message_chain  # MessageChain (iterate directly)

    # Reply to the current conversation
    await event_context.reply(MessageChain([Plain(text="hello")]))

    # Block default pipeline behavior
    event_context.prevent_default()

    # Block subsequent plugins
    event_context.prevent_postorder()
```

## 插件配置类型

`manifest.yaml` 的 `spec.config` 支持的 `type` 值：

| 类型 | 说明 | 值 |
|---|---|---|
| `string` | 文本输入 | string |
| `int` / `integer` | 数字输入 | int |
| `float` | 小数输入 | float |
| `bool` / `boolean` | 开关 | bool |
| `select` | 下拉列表（需要 `options`） | string |
| `prompt-editor` | 多行提示词编辑器 | string |
| `llm-model-selector` | LLM 模型选择界面 | UUID 字符串 |
| `bot-selector` | 机器人选择界面 | UUID 字符串 |

示例：让用户选择插件使用的模型：

```yaml
spec:
  config:
    - name: model
      type: llm-model-selector
      label:
        en_US: 'LLM Model'
        zh_Hans: 'LLM 模型'
      description:
        en_US: 'Select the LLM model. Falls back to first available if not set.'
        zh_Hans: '选择 LLM 模型。未设置时使用第一个可用模型。'
      required: false
```

在插件代码中读取配置：

```python
model_uuid = self.get_config().get("model")
```

## 仅 EventListener 插件模式 [#eventlistener-only-plugin-pattern]

适用于响应消息但不使用指令或工具的插件（例如自动总结 URL、收集消息、翻译）：

```
MyPlugin/
├── manifest.yaml       # Only EventListener in spec.components
├── main.py             # BasePlugin with shared logic (fetch, LLM calls)
├── components/
│   └── event_listener/
│       ├── detector.yaml
│       └── detector.py
└── requirements.txt
```

**manifest.yaml** — 仅声明 EventListener：

```yaml
spec:
  components:
    EventListener:
      fromDirs:
      - path: components/event_listener/
```

**detector.py** — 挂接 `*MessageReceived`，提取文本、处理、回复：

```python
@self.handler(events.PersonMessageReceived)
async def on_msg(event_context: context.EventContext):
    event = event_context.event
    text_parts = []
    for component in event.message_chain:
        if isinstance(component, platform_message.Plain):
            text_parts.append(component.text)
    text = "".join(text_parts).strip()
    
    if should_handle(text):
        event_context.prevent_default()
        event_context.prevent_postorder()
        result = await self.plugin.process(text)
        await event_context.reply(platform_message.MessageChain([
            platform_message.Plain(text=result)
        ]))
```

**关键：** 通过 `self.plugin`（BasePlugin 实例）访问共享插件逻辑。


## 后台工作（独占插件） [#background-work-dedicated-plugins]

适用于 Plugin Runtime 中 `langbot-plugin` >= 0.7.30 的未经认证插件。
较旧 Runtime 上，`get_config()` 在 `initialize()` 内为 `{}`，后台调用因 `Plugin invocation has ended` 失败。
已认证（共享）插件完全不得这样做。

### 轮询外部来源并向群组推送

```python
import asyncio
import logging

from langbot_plugin.api.definition.plugin import BasePlugin
from langbot_plugin.api.entities.builtin.platform import message as platform_message

logger = logging.getLogger(__name__)


class FeedPlugin(BasePlugin):
    async def initialize(self):
        # Config is readable here; a config save restarts the plugin.
        if not self.get_config().get("api_token"):
            logger.warning("api_token is empty; polling disabled")
            return
        self._poll_task = asyncio.create_task(self._poll_loop())  # keep the reference

    async def _poll_loop(self):
        while True:
            config = self.get_config()
            try:
                for item in await fetch_new_items(config):
                    await self.send_message(
                        bot_uuid=config["bot"],          # bot-selector field
                        target_type="group",
                        target_id=config["group_id"],    # platform session ID
                        message_chain=platform_message.MessageChain(
                            [platform_message.Plain(text=item)]
                        ),
                    )
            except Exception:
                logger.exception("poll round failed")  # never let the loop die
            await asyncio.sleep(int(config.get("interval_seconds", 300)))
```

用插件存储（`set_plugin_storage` / `get_plugin_storage`）去重，不使用插件目录下的 JSON 文件：
升级时插件目录会被替换。

### 快速确认 Webhook，随后发送

```python
import asyncio

from langbot_plugin.api.definition.components.webhook import (
    Webhook, WebhookRequest, WebhookResponse,
)


class AlertWebhook(Webhook):
    async def handle(self, request: WebhookRequest) -> WebhookResponse:
        config = self.plugin.get_config()
        if request.query.get("token") != config.get("webhook_token"):
            return WebhookResponse.json({"status": "unauthorized"}, status=401)
        payload = request.json_body()
        # Keep a reference; the send continues after this handler returns.
        self.plugin.pending = asyncio.create_task(self.plugin.forward(payload))
        return WebhookResponse.json({"status": "accepted"}, status=202)
```

### 应识别的症状

| 症状 | 原因 |
| --- | --- |
| 配置页已填写，但插件启动时记录「未配置」 | Runtime SDK < 0.7.30（`initialize()` 内配置为空），或已认证插件在 `initialize()` 内读取配置 |
| 后台任务出现 `RuntimeError: Plugin invocation has ended` | Runtime SDK < 0.7.30，或已认证（共享）插件执行后台工作 |
| 外部系统收到 Webhook 的 `404` | 插件已重新安装，URL 中的安装 UUID 已改变 |
| 外部系统收到 `401`/`403` | 插件自身的调用方检查失败（缺少 `?token=` 等） |
| Workspace 有机器人却出现「未找到此群的机器人」 | 代码将 `get_bots()` 项当作 UUID 字符串；实际为字典（`bot["uuid"]`） |
