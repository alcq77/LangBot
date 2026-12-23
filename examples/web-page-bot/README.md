# 页面机器人适配器 — 嵌入演示

> 中文 | [中文版](./README.zh.md)

一个独立的自包含 HTML 页面，用于演示 LangBot **页面机器人**（`web_page_bot`）的可嵌入聊天组件：
只需一个 `<script>` 标签即可嵌入任何网站。

完整指南：[docs.langbot.app — 页面机器人](https://langbot.app/docs/en/usage/platforms/webpage)。

## 文件

| 文件 | 说明 |
|---|---|
| `index.html` | **浏览器演示**：打开页面，连接一个正在运行的 LangBot 实例和你创建的页面机器人，页面便会加载真实嵌入式组件，让你像网站访问者一样与机器人聊天。零依赖，无须构建。 |

## 使用方法

1. 在 LangBot WebUI 中创建采用页面机器人（`页面机器人`）适配器的机器人，并绑定到可用的流水线。
   从生成的嵌入代码中复制**机器人 UUID**。
2. 在浏览器中打开 `index.html`。以下任一方式均可：
   - 双击文件；或
   - 启动文件夹服务：`python3 -m http.server 8930`，然后打开
     `http://localhost:8930/examples/web-page-bot/`。
3. 填写：
   - **LangBot 基础 URL**：浏览器可访问的实例地址（例如 `http://localhost:5300` 或你的公网地址）。
   - **页面机器人 UUID**：第一步获取的值。
   - **组件标题**：可选，用于设置 `data-title` 属性。
4. 点击 **Load widget（加载组件）**。右下角会出现悬浮聊天气泡，点击即可聊天。

页面还会显示可直接粘贴到网站（`</body>` 之前）的准确 `<script>` 代码片段，
编辑字段时将实时更新。

## 演示内容

- 嵌入契约：`<script data-title="…" src="<base>/api/v1/embed/<uuid>/widget.js"></script>`。
- LangBot 按机器人 UUID 提供已预配置的 `widget.js`，标题、气泡图标、语言及可选的 Cloudflare Turnstile 防护
  全部来自机器人配置，无须改动页面。
- 消息通过 WebSocket 传到机器人绑定的流水线，回复以流式形式返回聊天气泡。

> 组件从 LangBot 实例加载 `widget.js`，因此**打开此页的浏览器必须能够访问基础 URL**。
> 如果 LangBot 运行在服务器上，请使用其公网地址，而不是 `localhost`。
