# HTTP Bot 适配器 — 集成指南

通过普通 HTTP 将**任意后端系统**与 LangBot 流水线集成。
通过带签名的 Webhook 推送消息；在回调 URL 上接收回复。
无需长连接，完整支持消息**聚合**（多条入站消息合并为一轮）
以及**多部分回复**（一轮 → 多条出站消息）。

此适配器适合**服务器到服务器**集成，例如工单系统、CRM、内部工具、自定义 Web 后端。
（对于浏览器内实时聊天组件，请改用可嵌入的 Web Page Bot。）

> **5 分钟目标：** 使用 [`examples/http-bot/`](../../examples/http-bot/) 中的参考客户端，
> 启动回调接收器、发送消息并观察多部分回复到达。

---

## 1. 概念模型

```
Your backend  ──(1) POST signed message──►  LangBot   /bots/<bot_uuid>
                                            (pipeline runs: aggregate → think → reply)
Your callback ◄─(2) POST signed reply(s)──  LangBot   one POST per reply part
```

- **(1) 入站**采用*发送并收集*方式：LangBot 立即响应 `202 Accepted`，**不**在该响应中返回流水线结果。
- **(2) 出站**回复随后以独立的带签名 POST 请求到达您的 `callback_url`。
  一轮可能产生**多次**回调（例如工具调用说明，随后最终答案）。
- 所有内容以**您指定的 `session_id`** 为键（例如工单号）。
  每个 `session_id` 映射至一个隔离 LangBot 会话。

---

## 2. 创建机器人

1. 在 LangBot 仪表板添加机器人并选择 **HTTP Bot** 平台。
2. 填写配置：

   | 字段 | 必填 | 备注 |
   |---|---|---|
   | **Inbound Signing Secret** | 是 | 后端使用它签名入站请求。 |
   | **Outbound Callback URL** | 是 | LangBot POST 回复的地址。**仅通过配置**，不可逐消息覆盖（SSRF 防护）。 |
   | **Outbound Signing Secret** | 否 | LangBot 用于签名回调；默认为入站密钥。 |
   | **Default Session Type** | 否 | `person`（默认）或 `group`。 |
   | **Require Inbound Signature** | 否 | 生产环境保持 `true`。 |
   | **Callback Timeout / Max Retries** | 否 | 默认：15 秒、3 次重试。 |

3. 将机器人绑定至**流水线**并**启用**。
4. 复制配置中显示的 **Inbound Webhook URL**，形如 `https://your-langbot/bots/<bot_uuid>`。

---

## 3. 签名方案

两个方向均使用相同的无依赖 HMAC-SHA256 方案：

```
signing_string = "{timestamp}." + raw_body_bytes
signature      = "sha256=" + hex(HMAC_SHA256(secret, signing_string))
```

作为请求头发送：

| 请求头 | 含义 |
|---|---|
| `X-LB-Timestamp` | Unix 秒。与服务器时间偏差超过 **±300 秒**时拒绝。 |
| `X-LB-Signature` | 对 `"{timestamp}." + body` 计算的 `sha256=<hex>`。 |
| `X-LB-Idempotency-Key` | *（可选，入站）* 去重键；以相同键重试返回 `409`。 |

以相同方式验证出站回调，使用**出站**密钥（若留空则使用入站密钥）。

签名验证后，Core 内联解析最多 4 KiB 的入站 JSON 正文。
更大的正文及禁用签名检查的配置使用有界执行器。
1 MiB 请求限制适用于两条路径。

六行参考实现位于 `examples/http-bot/client.py`（`sign()` / `verify()`）；
Node/TS 版本位于 `client.ts`。

---

## 4. 发送第一条消息（curl）

```bash
BOT="https://your-langbot/bots/<bot_uuid>"
SECRET="your-inbound-secret"
BODY='{"session_id":"ticket-10293","message":[{"type":"Plain","text":"Export keeps failing on the dashboard."}]}'
TS=$(date +%s)
SIG="sha256=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$SECRET" -r | cut -d' ' -f1)"

curl -sS -X POST "$BOT" \
  -H "Content-Type: application/json" \
  -H "X-LB-Timestamp: $TS" \
  -H "X-LB-Signature: $SIG" \
  -d "$BODY"
# -> 202 {"code":0,"msg":"accepted","data":{"session_id":"ticket-10293","accepted_message_id":"in_...","aggregating":true}}
```

回复随后将以 POST 方式发送到配置的回调 URL。

---

## 5. 入站请求格式

`POST /bots/{bot_uuid}`

```jsonc
{
  "session_id": "ticket-10293",     // REQUIRED. Your stable id. Maps 1:1 to a LangBot session.
  "session_type": "person",         // optional: "person" | "group"; default from config
  "sender": {                       // optional metadata, surfaced to the pipeline/plugins
    "id": "user-5567",
    "name": "Alice"
  },
  "message": [                      // REQUIRED. A LangBot MessageChain (array of segments).
    { "type": "Plain", "text": "Export keeps failing on the dashboard." },
    { "type": "Image", "url": "https://example.com/screenshot.png" }
  ]
}
```

**消息段。** 文本使用 `{"type":"Plain","text":"..."}`。
图片使用 `{"type":"Image","url":"..."}`（或 `base64`）。
其他支持类型：`Voice`、`File`、`At`、`Quote`。

> 注意：正文**不**接收回调 URL，仅从机器人配置获取。
> 这是有意设计（防止获得入站密钥的攻击者将回复重定向至任意主机）。

### 聚合（N → 1）

若流水线启用**消息聚合**，在聚合窗口内发送多条具有**相同 `session_id`** 的消息，
将合并为**一轮**流水线处理。无需特殊标记，只需复用 `session_id`。

---

## 6. 出站回调格式

LangBot 将每个回复部分 POST 至您的 `callback_url`：

```jsonc
{
  "session_id": "ticket-10293",     // echoes the inbound session
  "reply_to": "in_01H...",          // the accepted_message_id this answers
  "sequence": 1,                    // 1-based ordinal within this turn
  "is_final": false,                // true on the last part of the turn
  "stream": false,                  // true for streamed chunks
  "message": [ { "type": "Plain", "text": "Looking into it…" } ],
  "timestamp": "2026-06-22T09:00:01Z"
}
```

端点应快速返回 `2xx`。非 2xx / 超时 → LangBot 使用指数退避重试（最多 `callback_max_retries`）。

### 多部分回复（1 → M）

一轮可发出多次回调，对给定会话按 **`sequence` 顺序**投递：

```
seq=1 is_final=false  "Checking your export logs…"
seq=2 is_final=false  "Found 2 failed exports."
seq=3 is_final=true   "Fixed — please try again."
```

按 `session_id` + `sequence` 拼接；收到 `is_final: true` 时轮次完成。

流式回复（`stream: true`）为累计快照：
流水线或 Agent 回复流发出的每个分块均携带到目前为止的完整回复文本。
调用方替换此前 `stream: true` 部分，而非追加。

---

## 7. 重置会话

为 `session_id` 开启新会话。这重置 Runner 会话状态并在未来模型调用中隐藏此前历史，
同时保留监控记录。其他会话不受影响；活跃任务必须完成后才能重置。

```
POST /bots/{bot_uuid}/reset
{ "session_id": "ticket-10293", "session_type": "person" }
→ 200 { "code":0, "msg":"reset", "data": { "session_id":"ticket-10293", "removed": true } }
```

签名方式与入站消息完全相同。

---

## 8. 同步便捷模式

若无需流式/多部分回复，只希望在同一 HTTP 调用获得一个回复，请 POST 至 `/sync`。
LangBot 等待轮次完成，并返回**合并**至一个数组的全部部分。
收集器以回复的 `resp_message_id` 为键，仅保留最新流式分块快照，
因此每条回复仅出现一次，内容为最终内容：

```
POST /bots/{bot_uuid}/sync
{ "session_id": "ticket-10293", "message": [ { "type":"Plain", "text":"hi" } ] }
→ 200 { "code":0, "msg":"ok",
        "data": { "session_id":"ticket-10293", "reply_to":"in_...",
                  "message": [ {"type":"Plain","text":"..."}, ... ] } }
```

这是**有损**模式（丢失 `sequence` / 流式边界），最多阻塞 `callback_timeout × 4` 秒。
实时或多部分场景优先使用回调模式。每个 `session_id` 仅允许一个在途 `/sync`。

收集等待最终回复且入站监听器完成。
Agent 仍在导出、发送输出文件时，其文本回复不会结束收集。
相同超时限制整个等待；超时不取消运行中的 Agent。
超时之后发送的回复采用正常回调投递。

---

## 9. 错误信封

```jsonc
{ "code": 40101, "msg": "invalid signature: signature_mismatch", "data": null }
```

| HTTP | code | 含义 |
|---|---|---|
| 202 | 0 | 已接受 |
| 400 | 40001 | 正文格式错误 / 缺少 `session_id` 或 `message` |
| 401 | 40101 | 签名错误/过期 |
| 409 | 40901 | 重复幂等键 |
| 413 | 41301 | 消息过大（>1 MiB） |
| 500 | 50001 | 内部错误 |

---

## 10. 五分钟端到端试用

```bash
cd examples/http-bot
pip install flask requests

# Terminal 1 — your callback receiver (point the bot's callback_url here, e.g. via a tunnel):
python client.py serve --port 8900 --secret SHARED_SECRET

# Terminal 2 — push a message:
python client.py push \
  --url https://your-langbot/bots/<bot_uuid> \
  --secret SHARED_SECRET \
  --session ticket-1 \
  --text "hello"
```

观察终端 1 打印每个回复部分（`[part ]` / `[FINAL]`）及其序号，
这就是 1→M 正常工作、签名已验证的表现。

机器可读契约位于 [`dev-docs/http-bot-openapi.json`](../http-bot-openapi.json)。

---

## 11. 安全检查清单

- 在生产环境保持 **Require Inbound Signature** 启用。
- 使用 **HTTPS** 回调 URL；URL 仅可通过配置设置（无逐消息覆盖）。
- 将密钥像密码一样对待；通过仪表板轮换。
- 入站路由在框架级别未经认证是**有意设计**，安全完全来自 HMAC 签名；
  因此绝不要在公开部署中禁用签名。

## 活动投递隔离

公开 `http_bot` ID 选择 `adapters/http_bot/adapter.py` 中的统一适配器。
预发布 ID `http-bot-omni` 解析到同一适配器。
它复用冻结的 HTTP 传输以进行签名、准入、出站队列/重试及带作用域重置，
并发出统一 EBA `message.received` 事件。保留 Source 组件和会话路由。

带签名的入站 `activity_events: true` 为该请求选择加入。
仅 Host 使用的 `reply_progress` 钩子通过已有签名队列发出带 `is_final: false` 的异步 `kind: activity` 回调。
默认不发出。同步运行单独收集活动（100 个条目，每项 2,000 字符），
绝不从进度发出 `_SyncCollector.done` 信号，仅为已选择加入的调用方添加 `data.activities`。
最终响应收集、文件及超时语义仍保留于已有传输中。
未引入新的 Workspace/Execution API 操作或 MCP 工具；这是带签名公开机器人入口协议。
