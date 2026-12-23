# WSL 注意事项

仅在处理 WSL 特有的细节时使用本参考文档。不要在此处放置通用 LangBot 启动或浏览器登录步骤。

<a id="network"></a>

## 网络

从 WSL 访问 GitHub 登录及模型提供方服务时可能需要代理。

可用的代理格式：

```bash
socks5://127.0.0.1:7890
```

绕过本地 LangBot：

```bash
localhost,127.0.0.1
```

快速检查：

```bash
curl -I --max-time 8 --proxy socks5h://127.0.0.1:7890 https://github.com
curl -I --max-time 3 "$LANGBOT_BACKEND_URL"
```

<a id="visible-browser"></a>

## 可见浏览器

如果 OAuth 需要可见浏览器，则 WSL 必须具备可用的显示路径。如果启动可见 Chromium 失败，请先检查本地 WSL GUI/X11 设置，再考虑调整 LangBot 配置。

<a id="common-failures"></a>

## 常见故障

- `ERR_NETWORK_CHANGED` 或 GitHub 访问超时：浏览器未使用 SOCKS 代理。
- LangBot 拒绝连接：后端未运行，或 WSL 无法访问后端。
- 用户无法输入凭据：浏览器为无头模式，或用户无法看到它。
