# HTTP Bot 适配器 — 参考客户端

> 中文 | [中文版](./README.zh.md)

面向 LangBot **HTTP Bot** 平台适配器的最小化、轻依赖客户端。
它们展示完整流程：请求签名、推送消息，以及在回调端点接收多段回复。

完整指南：[docs.langbot.app — HTTP Bot](https://langbot.app/docs/en/usage/platforms/http-bot)。
机器可读契约：[`dev-docs/http-bot-openapi.json`](../../dev-docs/http-bot-openapi.json)。

## 文件

| 文件 | 说明 |
|---|---|
| `playground.py` | **交互式浏览器调试台**：在浏览器中打开的单文件 Web 应用，与正在运行的 `http_bot` 机器人聊天，并实时观察签名 / 202 响应 / 回调。无额外依赖。 |
| `client.py` | Python 客户端及 Flask 回调接收器（`pip install flask requests`）。 |
| `client.ts` | TypeScript/Node 18+ 客户端及回调接收器，**零依赖**（`npx tsx client.ts`）。 |

三者均实现相同 HMAC-SHA256 方案（`sha256=hex(HMAC(secret, "{timestamp}." + body))`），
已经与适配器逐字节验证一致。

## 交互调试台（推荐先运行）

自包含 Web 调试台：在浏览器中输入消息，为消息签名后 POST 到**正在运行的** `http_bot` 机器人，
机器人的回复流式返回页面；调试面板展示签名、`202` 确认及各回调的 `sequence` / 签名验证结果。

```bash
# From the LangBot repo root, with the backend already running:
PUBLIC_IP=<your-host-ip> ./.venv/bin/python examples/http-bot/playground.py
# then open  http://<your-host-ip>:8920/
```

启动时，从 `data/langbot.db` 读取 LangBot API 密钥及 `http_bot` 机器人，
通过 LangBot API 配置该机器人（入站/出站密钥及 `callback_url`）指向调试台本身；
机器人热加载，无须重启。前提：已启用 `http_bot` 机器人且绑定有效流水线，浏览器可访问端口 `8920`。

环境变量设置：`PUBLIC_IP`（默认 `127.0.0.1`）、`PLAYGROUND_PORT`（默认 `8920`）。

## 无界面客户端

```bash
# Python — Terminal 1: callback receiver (your callback_url target)
python client.py serve --port 8900 --secret SHARED_SECRET

# Python — Terminal 2: push a message
python client.py push --url https://your-langbot/bots/<BOT_UUID> \
    --secret SHARED_SECRET --session ticket-1 --text "hello"

# blocking sync mode
python client.py sync  --url https://your-langbot/bots/<BOT_UUID> \
    --secret SHARED_SECRET --session ticket-1 --text "hello"

# reset a session
python client.py reset --url https://your-langbot/bots/<BOT_UUID> \
    --secret SHARED_SECRET --session ticket-1
```

```bash
# TypeScript (Node 18+)
npx tsx client.ts serve 8900 SHARED_SECRET
npx tsx client.ts push  https://your-langbot/bots/<BOT_UUID> SHARED_SECRET ticket-1 "hello"
```

机器人回复时，接收器按段打印回复及对应 `sequence`，最后一段带有 `[FINAL]` 标记，
即 1→M 多段回复模式的实际效果。

> LangBot 必须能访问机器人的 `callback_url`。本地测试时可通过隧道（cloudflared / ngrok）
> 暴露接收器，并在机器人配置中设置该 URL。
