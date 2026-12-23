# HTTP Bot 适配器 — 设计文档

> 状态：**已实现** · 分支：`feat/http-bot-adapter` · 作者：LangBot Core
>
> 一等、**独立的**消息平台适配器（`http_bot`），使任意外部系统（例如 LangBot Space
> 工单系统、内部后台、CRM、自定义 Web 应用）通过普通 HTTP 与 LangBot 流水线交互：
> **入站**通过 POST 推入消息，**出站**通过回调 URL 接收回复，
> 完整支持流水线原生 N→1 聚合与 1→M 多回复语义，**无需**维持长期 WebSocket 连接。
>
> **此分支交付：**
> - `src/langbot/pkg/platform/sources/http_bot.yaml` — 适配器清单（自动发现）
> - `src/langbot/pkg/platform/sources/http_bot.py` — `HttpBotAdapter`
> - `src/langbot/pkg/platform/sources/http_bot_signing.py` — HMAC 辅助函数
> - `src/langbot/pkg/platform/sources/http_bot.svg` — 图标
> - `dev-docs/platforms/http-bot.md` — 集成指南
> - `dev-docs/http-bot-openapi.json` — 机器可读契约
> - `examples/http-bot/` — Python + TypeScript 参考客户端
>
> **最终决策（解决原开放问题）：**
> 1. 回调 URL **仅来自配置**，绝不接受逐消息设置（关闭 SSRF 路径）。
> 2. **提供会话重置**：`POST /bots/<uuid>/reset`，以 `session_id` 为键。
> 3. **提供参考客户端**：`examples/http-bot/client.py` + `client.ts`。
> 4. **包含同步便捷模式**：`POST /bots/<uuid>/sync`（选择加入，有损）。

---

## 1. 背景与动机

### 1.1 具体需求

LangBot Space 希望使用 LangBot 流水线作为**工单处理**的大脑。
集成面向**服务端到服务端**：Space 后端将用户工单消息推入 LangBot，并将 LangBot 回复渲染回工单线程。

该交互**不是**请求/响应形态：

- **N → 1**：用户可能连续发送多条消息（“应用崩溃了”……“点击导出时”……“这是截图”）。
  流水线的**消息聚合**功能应进行防抖，将它们合并成一轮。
- **1 → N**：单轮可能产生**多条**出站消息——工具/函数调用叙述进度、插件发出多张卡片、流式答案拆为多个块。

### 1.2 现有选项为何不适用

LangBot 当时恰好暴露一条**不**绑定特定 IM 厂商的外部可达流水线驱动方式：
**WebSocket** 路径（仪表板调试使用 `/api/v1/pipelines/<uuid>/ws/connect`，
可嵌入 Web 组件使用 `/api/v1/embed/<bot_uuid>/ws/connect`）。

对于服务端到服务端集成，WebSocket 路径存在实际阻力：

| 问题 | 详情 |
|---|---|
| 长连接 | 本质只是发送并收集结果的工作负载，却要求调用者维护 socket、心跳和重连逻辑。 |
| 会话身份 | 入站消息以临时 `connection_id`（`websocket_{connection_id}`）为键；调用者**无法提供稳定且具有业务意义的会话 ID**（如工单号）。无法表达多工单隔离。 |
| 认证不匹配 | 调试 socket 由**仪表板 JWT** 保护（不得交给外部服务）；嵌入 socket 由 **Cloudflare Turnstile** 保护（后端无法满足的*浏览器*人工验证）。两者都不是服务端到服务端凭据。 |
| 内存中、单进程状态 | 会话历史存于进程内存，重启即丢失。 |

> **关键认识。** 调用者需要的 N→1 / 1→M 行为并非由 WebSocket 提供，
> 而是由**流水线**提供（聚合 + 适配器可以任意次数调用 `reply_message`）。
> 因此这些语义**独立于传输方式**。可以通过更轻量的 HTTP 传输实现完全相同的语义。

### 1.3 为何采用*新的独立*适配器（而非重构现有适配器）

要求明确：**不得复用/派生现有厂商适配器。**
厂商适配器（`lark`、`wecom`、`qqofficial`、`slack` 等）带有厂商特定签名方案、负载形状及消息段映射。
将其中之一改造为“通用”模式会使公开集成界面耦合到某家厂商的特殊细节，
从而使所有开发者的体验变差。

因此将 `http_bot` 作为干净、独立的适配器交付，其**整个契约由 LangBot 自己拥有**，
有文档、有版本，且从头到尾围绕*集成方*开发体验设计。

---

## 2. 目标与非目标

### 目标

- **G1** 独立的 `http_bot` 适配器，可像其他平台适配器一样在仪表板中选择，有独立配置 schema 和文档。
- **G2** **入站**：外部系统向稳定的 LangBot URL POST 消息，携带**调用者定义的 `session_id`**，与 LangBot 会话一一对应。
- **G3** **出站**：LangBot 向调用者配置的**回调 URL** POST 每条回复；一轮可产生**多个**回调。
- **G4** 保留流水线原生 **N→1 聚合**和 **1→M 多回复**。
- **G5** 服务端到服务端**认证**：双向共享秘密 HMAC 请求签名（无 JWT、无 Turnstile、无长期 socket）。
- **G6** **优秀开发体验**：可复制粘贴的 curl、小型参考客户端、OpenAPI 片段、幂等性、清晰错误 envelope 及本地 echo 服务配置方法。

### 非目标

- 不替换或弃用 WebSocket/嵌入组件路径（它仍适用于*浏览器*上的实时流式聊天 UI）。
- 非同步“一次请求 → 一次响应”RPC（明确拒绝：无法表达 1→M；可选同步便捷模式见 §9）。
- v1 不内置消息**持久化/重放**（回调为至少一次、尽力而为；持久性由调用者负责，见 §8）。
- v1 不提供多租户 API 密钥管理 UI（每机器人一个秘密；见 §11）。

---

## 3. LangBot 如何路由消息（接入的部分）

理解现有流程是降低此适配器成本的关键。
消息经过以下阶段（已针对当时的 `master` 验证）：

```
                INBOUND                                         OUTBOUND
 external POST ─┐                                       ┌─ reply_message()
               ▼                                        │  reply_message_chunk()
  POST /bots/<bot_uuid>            (unified webhook router, AuthType.NONE)
               │  webhooks.py → adapter.handle_unified_webhook(bot_uuid, path, request)
               ▼                                        │
  HttpBotAdapter.handle_unified_webhook                 │  (called 0..N times
   • verify HMAC signature                              │   per turn by the
   • parse {session_id, message[]}                      │   pipeline / plugins)
   • build FriendMessage / GroupMessage                 │
   • fire registered listener  ───────────────┐        │
               │                               │        │
               ▼                               ▼        │
  botmgr.on_friend_message / on_group_message           │
   • (optional) webhook_pusher fan-out                  │
   • msg_aggregator.add_message(...) ── N→1 debounce ──►│
               │                                        │
               ▼                                        │
  query_pool → pipeline.run()  ─── invokes adapter ─────┘
                                    reply methods 1..M times
```

依赖的两个框架事实：

1. **N→1 聚合无需额外实现。** `botmgr` 将每个入站事件交给
   `self.ap.msg_aggregator.add_message(...)`，按 `session_id` 防抖，
   将连续消息合并为一个流水线轮次（`pkg/pipeline/aggregator.py`）。
   适配器无需特殊处理。

2. **1→M 无需额外实现。** 流水线（及链中任意插件）每轮可以按需要**任意次数**调用
   `adapter.reply_message()` / `reply_message_chunk()`。
   适配器唯一任务是向外投递每次调用。
   对 `http_bot` 而言，这意味着：**每次调用一个出站回调 POST。**

3. **统一入站路由已经存在。** `WebhookRouterGroup`
   （`pkg/api/http/controller/groups/webhooks.py`）将
   `POST /bots/<bot_uuid>[/<path>]`（认证 `NONE`）映射到
   `adapter.handle_unified_webhook(bot_uuid, path, request)`。`http_bot`
   实现该方法，因此**无需注册任何新路由**即可访问；它自行验证签名，与厂商 Webhook 适配器完全相同。

> 实质新增代码为：一个 `http_bot.py` 适配器、一个 `http_bot.yaml`
> schema、签名辅助函数及文档。无需变更路由器、聚合器或流水线。

---

## 4. 架构概览

```
┌────────────────────┐         (1) inbound: POST signed message
│  External system   │  ──────────────────────────────────────────────►  ┌──────────────────────┐
│ (LangBot Space,    │         POST /bots/<bot_uuid>                      │      LangBot         │
│  CRM, web app …)   │         X-LB-Signature, X-LB-Timestamp             │                      │
│                    │         { session_id, message:[...] }              │  HttpBotAdapter      │
│  - callback server │  ◄──────────────────────────────────────────────  │   (platform/sources) │
│    (receives       │         (4) outbound: POST signed reply(s)         │                      │
│     replies)       │         POST <callback_url>                        │  pipeline + aggregator│
└────────────────────┘         X-LB-Signature, X-LB-Timestamp            └──────────────────────┘
                               { session_id, sequence, is_final,
                                 message:[...] }      (sent 1..M times)
```

- HTTP 层适配器**跨请求无状态**；会话连续性由 `session_id` 携带，通过 LangBot 正常会话管理器解析。
- **入站**与**出站**是**独立 HTTP 交换**。LangBot 不将流水线结果作为入站 POST 的响应，而是 `202 Accepts` 接收，之后将回复 POST 至回调 URL。这使 1→M 自然成立。

---

## 5. 配置 Schema（`http_bot.yaml`）

遵循现有 `MessagePlatformAdapter` 清单约定（参见 `slack.yaml`）。字段：

| 字段 | 类型 | 必填 | 用途 |
|---|---|---|---|
| `inbound_secret` | string（secret） | 是 | **调用者**用于签署入站 POST 的 HMAC 密钥；LangBot 验证。 |
| `callback_url` | string（url） | 否* | LangBot 回复 POST 的目标。*如果调用者逐消息提供 `callback_url`（见 §6.1），此项可选；这里保存静态默认值。 |
| `outbound_secret` | string（secret） | 否 | LangBot 用于签署出站回调的 HMAC 密钥；调用者验证。为空时默认为 `inbound_secret`。 |
| `default_session_type` | enum `person`/`group` | 否 | 消息省略 `session_type` 时的默认值。默认 `person`。 |
| `signature_required` | bool | 否 | 若为 `false`，跳过入站签名检查（仅开发，记录警告）。默认 `true`。 |
| `callback_timeout` | int（秒） | 否 | 每次回调 HTTP 超时。默认 `15`。 |
| `callback_max_retries` | int | 否 | 遇 5xx/超时时进行带退避的重试。默认 `3`。 |
| `webhook_url` | webhook-url（显示） | — | 只读字段，像其他 Webhook 适配器一样渲染入站 URL `…/bots/<bot_uuid>` 供复制粘贴。 |

清单草图（为简洁省略 i18n 标签）：

```yaml
apiVersion: v1
kind: MessagePlatformAdapter
metadata:
  name: http_bot
  label: { en_US: "HTTP Bot", zh_Hans: "HTTP 通用接入" }
  description:
    en_US: "Integrate any backend over plain HTTP. Push messages in, receive replies on a callback URL. Server-to-server, no long-lived connection."
    zh_Hans: "通过 HTTP 接入任意后端系统。推入消息、在回调地址接收回复。面向服务间集成，无需长连接。"
  icon: http_bot.svg
spec:
  categories: [popular, global]
  help_links:
    zh: https://langbot.app/docs/zh/platforms/http-bot
    en: https://langbot.app/docs/en/platforms/http-bot
  config:
    - { name: inbound_secret,       type: string, required: true,  default: "" }
    - { name: callback_url,         type: string, required: false, default: "" }
    - { name: outbound_secret,      type: string, required: false, default: "" }
    - { name: default_session_type, type: select, required: false, default: "person",
        options: [person, group] }
    - { name: signature_required,   type: boolean, required: false, default: true }
    - { name: callback_timeout,     type: integer, required: false, default: 15 }
    - { name: callback_max_retries, type: integer, required: false, default: 3 }
    - { name: webhook_url,          type: webhook-url, required: false, default: "" }
execution:
  python:
    path: ./http_bot.py
    attr: HttpBotAdapter
```

---

## 6. HTTP 契约（开发体验界面）

### 6.1 入站 — 将消息推入 LangBot

```
POST /bots/{bot_uuid}
Content-Type: application/json
X-LB-Timestamp: 1718000000
X-LB-Signature: sha256=<hex hmac>
X-LB-Idempotency-Key: <uuid>        # optional, dedup window
```

请求体：

```jsonc
{
  "session_id": "ticket-10293",        // REQUIRED. Caller-defined. Maps 1:1 to a LangBot session.
  "session_type": "person",            // optional, "person" | "group"; default from config
  "sender": {                          // optional metadata, surfaced to pipeline/plugins
    "id": "user-5567",
    "name": "Alice"
  },
  "message": [                         // REQUIRED. A LangBot MessageChain (list of segments).
    { "type": "Plain", "text": "Export keeps failing on the dashboard." },
    { "type": "Image", "url": "https://.../screenshot.png" }
  ]
}
```

响应（LangBot **不会**阻塞等待流水线）：

```jsonc
// 202 Accepted
{
  "code": 0,
  "msg": "accepted",
  "data": {
    "session_id": "ticket-10293",
    "accepted_message_id": "in_01H....",   // server-assigned id for this inbound message
    "aggregating": true                    // true if buffered by the aggregator
  }
}
```

**N→1 实际行为。** 在聚合窗口内发出三个具有同一 `session_id` 的 POST → 流水线**运行一次**，合并三条消息。
无需特殊标志；流水线上启用聚合器时，这是其默认行为。

### 6.2 出站 — LangBot 向你的回调投递回复

对于流水线发出的每个 `reply_message` / `reply_message_chunk`，LangBot 向 `callback_url` 发起 POST：

```
POST {callback_url}
Content-Type: application/json
X-LB-Timestamp: 1718000001
X-LB-Signature: sha256=<hex hmac over body>
```

请求体：

```jsonc
{
  "session_id": "ticket-10293",         // echoes the inbound session
  "reply_to": "in_01H....",             // the inbound message id this answers
  "sequence": 1,                        // 1-based ordinal within this turn (for 1→M ordering)
  "is_final": false,                    // false for intermediate/streamed parts
  "stream": false,                      // true when this is a streamed chunk
  "message": [
    { "type": "Plain", "text": "Looking into it — checking your export logs…" }
  ],
  "timestamp": "2026-06-22T09:00:01Z"
}
```

**1→M 实际行为。** 触发函数调用随后产生最终答案的轮次，例如生成：

```
POST callback  → { sequence: 1, is_final: false, message: ["Checking logs…"] }
POST callback  → { sequence: 2, is_final: false, message: ["Found 2 failed exports."] }
POST callback  → { sequence: 3, is_final: true,  message: ["Fixed. Try again now."] }
```

调用者按 `session_id` + `sequence` 拼接，在收到 `is_final: true` 时知道轮次完成。

回调端点应快速返回 `200`。非 2xx 触发带退避重试（`callback_max_retries`）。

### 6.3 错误 envelope（入站）

一致、机器可读；永不泄漏内部细节：

```jsonc
{ "code": 40101, "msg": "invalid signature", "data": null }
```

| HTTP | code | 含义 |
|---|---|---|
| 202 | 0 | 已接收 |
| 400 | 40001 | 畸形请求体 / 缺少 `session_id` 或 `message` |
| 401 | 40101 | 签名错误/过期 |
| 403 | 40301 | 机器人禁用 |
| 404 | 40401 | bot_uuid 未找到 / 非 `http_bot` 适配器 |
| 409 | 40901 | 幂等键重复（已接受） |
| 413 | 41301 | 消息过大 |
| 500 | 50001 | 内部错误 |

---

## 7. 签名方案（双向）

对称、无依赖的 HMAC-SHA256——在任意语言中都容易实现。

```
signing_string = "{timestamp}.{raw_request_body}"
signature      = "sha256=" + hex(HMAC_SHA256(secret, signing_string))
```

验证规则：

- 如果 `|now - timestamp| > 300s` 则拒绝（重放窗口）。
- 常量时间比较（`hmac.compare_digest`）。
- 入站使用 `inbound_secret` 验证；出站使用 `outbound_secret` 签名（回退至 `inbound_secret`）。
- `signature_required: false` 绕过验证**并记录警告**——仅适用于可信网络后的本地开发。

参考（Python，约 6 行）：

```python
import hmac, hashlib, time

def sign(secret: str, body: bytes, ts: int | None = None) -> tuple[str, str]:
    ts = ts or int(time.time())
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256)
    return str(ts), "sha256=" + mac.hexdigest()
```

---

## 8. 投递语义与可靠性

- **入站**：`202 Accepted` 表示*已入队*，而非*已处理*。使用 `X-LB-Idempotency-Key` 让客户端安全重试（去重窗口，例如 10 分钟）。
- **出站**：**至少一次**、尽力而为。超时/5xx 时使用指数退避重试，最大次数 `callback_max_retries`。一个 `session_id` 的回调按 `sequence` **顺序**投递（每会话串行）；跨会话可交错。
- **v1 无持久化**：如果 LangBot 在轮次中途重启，进行中的回调可能丢失。持久重放延期（见 §13）。要求恰好一次的调用者应按 `(session_id, reply_to, sequence)` 去重。
- **背压**：适配器不得因慢回调阻塞流水线——出站 POST 在每会话有序队列上运行，并使用配置的超时。

---

## 9. 可选：同步便捷模式（v1.1，由标志控制）

有些简单调用者确实希望“POST 消息，在 HTTP 响应中得到回复”，且不关心流式/多段输出。
可提供**选择加入**的同步端点，内部等待 `is_final`，并将所有 1→M 部分**折叠**为一个数组：

```
POST /bots/{bot_uuid}/sync     →    200 { session_id, message: [ ...all parts concatenated... ] }
```

实现方式是附加每请求 future，在最终回复时解析并具有硬超时。
这是相同机制的**便捷包装层**，明确记录流式/顺序有损。不在 v1 核心范围。

---

## 10. 适配器实现草图（`platform/sources/http_bot.py`）

实现 `AbstractMessagePlatformAdapter`。关键方法：

```python
class HttpBotAdapter(AbstractMessagePlatformAdapter):
    listeners: dict = pydantic.Field(default_factory=dict, exclude=True)

    # --- inbound -------------------------------------------------------
    async def handle_unified_webhook(self, bot_uuid, path, request):
        body = await request.get_body()
        if self.config.get("signature_required", True):
            if not self._verify(request, body):
                return jsonify({"code": 40101, "msg": "invalid signature"}), 401
        data = json.loads(body)
        session_id    = data["session_id"]                 # caller-defined identity
        session_type  = data.get("session_type", self.config.get("default_session_type", "person"))
        chain         = MessageChain.model_validate(data["message"])
        event         = self._build_event(session_type, session_id, data.get("sender"), chain)
        # remember where to send replies for this session
        self._callback_for[session_id] = data.get("callback_url") or self.config.get("callback_url")
        # fire the registered listener → botmgr → msg_aggregator (N→1) → pipeline
        if type(event) in self.listeners:
            asyncio.create_task(self.listeners[type(event)](event, self))
        return jsonify({"code": 0, "msg": "accepted",
                        "data": {"session_id": session_id, "accepted_message_id": event.message_id}}), 202

    # --- outbound (called 1..M times per turn by the pipeline) ---------
    async def reply_message(self, message_source, message, quote_origin=False):
        return await self._post_callback(message_source, message, is_final=True, stream=False)

    async def reply_message_chunk(self, message_source, bot_message, message,
                                  quote_origin=False, is_final=False):
        return await self._post_callback(message_source, message, is_final=is_final, stream=True)

    async def is_stream_output_supported(self) -> bool:
        return True

    def register_listener(self, event_type, func):   self.listeners[event_type] = func
    def unregister_listener(self, event_type, func): self.listeners.pop(event_type, None)
    async def run_async(self): pass     # nothing to poll; purely webhook-driven
    async def kill(self): pass
```

`_post_callback` 解析会话回调 URL、分配下一 `sequence`、签署请求体，并将有序且可重试的 POST 入队。

会话→回调映射保存在以 `session_id` 为键的小型内存 dict 中
（v1 可接受；在入站时捕获该轮次回调 URL，因此即使之后配置变化，回复仍有目的地）。

---

## 11. 安全考虑

- **框架级入站路由为 `AuthType.NONE`**（与所有 Webhook 适配器相同）——适配器**必须**自行强制执行 HMAC。默认 `signature_required: true`。
- **时间戳窗口**（±300 秒）+ 幂等键缓解重放。
- **callback_url 上的 SSRF**：验证 scheme（生产使用 `https`），并考虑白名单/阻止私有 CIDR，因为 LangBot 发起 POST。记录此设计；可行时在代码中强制实施。
- **秘密存储**：秘密像其他适配器凭据一样保存在机器人 `adapter_config` 中；在仪表板作为 `type: string`/secret 显示。
- v1 **每机器人一个秘密**。逐调用者密钥轮换/多个密钥为未来增强（§13）。

---

## 12. 开发者体验（明确交付物）

独立适配器的意义在于**集成体验舒适**。v1 交付：

1. **`dev-docs/platforms/http-bot.md`** — 面向任务的集成指南：创建机器人 → 复制入站 URL → 设置秘密 → 启动回调端点 → 发送首条消息 → 处理 1→M。
2. 首条消息的**可复制粘贴 curl**（含可用的一行签名命令）。
3. `examples/http-bot/` 中的**参考客户端**（各 ≤50 LOC）：
   `client.py`（推送 + Flask/Quart 回调接收器）及 `client.ts`。
4. **OpenAPI 片段** `dev-docs/http-bot-openapi.json`，描述入站和回调形态，使集成方可生成代码。
5. **本地 echo 配置方法**：一个打印每条回复的一条命令回调服务端，使开发者不到五分钟即可看到 N→1 和 1→M 工作。
6. **Postman/Hoppscotch 集合**（可选提升项）。

开发体验验收检查：*从未接触过 LangBot 的开发者仅凭文档，能在 10 分钟内推入消息并在自己的回调上观察到多段回复。*

### 快速开始（curl）

```bash
BOT=https://your-langbot/bots/2f1c....
SECRET=supersecret
BODY='{"session_id":"ticket-10293","message":[{"type":"Plain","text":"hello"}]}'
TS=$(date +%s)
SIG="sha256=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$SECRET" -r | cut -d' ' -f1)"
curl -sS -X POST "$BOT" \
  -H "Content-Type: application/json" \
  -H "X-LB-Timestamp: $TS" \
  -H "X-LB-Signature: $SIG" \
  -d "$BODY"
```

---

## 13. 未来工作

- **持久出站队列**（持久化 + 跨重启重放；恰好一次）。
- 带轮换和作用域的**每调用者 API 密钥**（多租户 Space 使用）。
- 核心稳定后提供**同步便捷端点**（§9）。
- **Server-Sent Events 出站选项**：适用于确实希望流式但无需全双工 socket 的调用者——单个 GET，服务端推送块。
- 为 `http_bot` 提供仪表板“**测试控制台**”（发送消息、观察回调），与现有 WebSocket 调试面板对应。

---

## 14. 推广 / 任务拆分

| # | 任务 | 涉及范围 |
|---|---|---|
| 1 | `http_bot.yaml` 清单 + 图标 | `platform/sources/` |
| 2 | `HttpBotAdapter`（入站验证、事件构建、出站队列） | `platform/sources/http_bot.py` |
| 3 | 签名辅助模块（共享） | `platform/sources/` 或 `utils/` |
| 4 | i18n 字符串（en/zh/ja） | 适配器 yaml + Web locale |
| 5 | 集成文档 `dev-docs/platforms/http-bot.md` | `docs/` |
| 6 | OpenAPI 片段 + 参考客户端 | `docs/`、`examples/http-bot/` |
| 7 | 测试：签名验证、N→1 聚合、1→M 顺序、重试 | `tests/` |
| 8 | （可选）callback_url 的 SSRF 防护 | 适配器 |

无需修改统一 Webhook 路由器、聚合器、QueryPool 或流水线。这是该设计的主要收益。

---

## 15. 已解决的决策

1. **回调 URL 信任**——**仅配置**。入站消息不得携带 `callback_url`；回复始终发往机器人配置 URL。关闭泄漏入站秘密可能重定向回复的 SSRF 路径。
2. **会话生命周期**——**`POST /bots/<uuid>/reset`**（请求体为 `{session_id,
   session_type?}`）从会话管理器删除匹配会话；下一条消息开启新对话。通过 `handle_unified_webhook` 的子路径路由实现。
3. **群组语义**——对于 `session_type: group`，`session_id` 为群组/launcher ID；`sender.id`（以及可选 `sender.group_name`）标识成员。一个 Space 工单映射为一个 `session_id`。
4. **背压**——有界每会话出站队列（maxlen 1000）；溢出时丢弃最旧回复并记录警告，使持续不可用的回调永远无法耗尽内存。

### 仍开放 / 延期（见 §13）

- 持久出站队列（持久化 + 跨重启重放）。
- 面向多租户 Space 使用的逐调用者 API 密钥，带轮换/作用域。
- SSE 出站选项和仪表板测试控制台。
