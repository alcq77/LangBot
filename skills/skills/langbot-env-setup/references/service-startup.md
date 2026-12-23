# 服务启动

无论使用何种操作系统或浏览器控制方式，均可参考本文档检查 LangBot 后端和前端是否就绪。首先读取 `skills/.env`，用用户提供的值或检测到的运行中服务覆盖默认值。

## 变量

- `LANGBOT_REPO`
- `LANGBOT_WEB_REPO`
- `LANGBOT_BACKEND_URL`
- `LANGBOT_FRONTEND_URL`
- `LANGBOT_DEV_FRONTEND_URL`

## 后端

从后端仓库启动 LangBot：

```bash
cd "$LANGBOT_REPO"
uv run main.py
```

正常启动应包含以下日志：

```text
Running on http://0.0.0.0:<backend-port>
Connected to plugin runtime.
Plugin langbot-team/LocalAgent initialized
```

快速检查：

```bash
curl -I --max-time 3 "$LANGBOT_BACKEND_URL/login"
```

如果 `bin/lbs env doctor` 报告 `LANGBOT_BACKEND_URL` 没有 TCP 监听器，
说明后端并未在配置的主机和端口运行。即使 `LANGBOT_FRONTEND_URL` 的独立前端可以访问，也不能证明后端已经就绪。

调试后端启动时，优先使用可见终端会话。分离式后台启动在本地 Agent 运行中可能隐藏进程提前退出的问题；如使用这种方式，应立即检查进程和监听器：

```bash
ps -eo pid,cmd | rg 'main.py|uv run main|langbot'
ss -ltnp | rg ':5300'
curl -I --max-time 3 "$LANGBOT_BACKEND_URL/login"
```

## 前端

从 Web 仓库启动新版前端：

```bash
cd "$LANGBOT_WEB_REPO"
VITE_API_BASE_URL="$LANGBOT_BACKEND_URL" pnpm dev --host 0.0.0.0
```

正常启动应包含：

```text
Local: <frontend-url>
```

快速检查：

```bash
curl -I --max-time 3 "$LANGBOT_FRONTEND_URL"
```

如果缺少 `VITE_API_BASE_URL`，Vite 仍然能够提供页面，但前端 API 调用可能发往前端端口，而非后端端口。这会造成登录、向导、流水线和调试聊天等浏览器用例的伪失败。

## 完成标志

只有所需的前端/后端地址均可访问，且所选浏览器控制方式能够打开 WebUI，环境配置才算完成。
