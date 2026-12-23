# Page UI 示例

此通知表单在 LangBot 的插件 Page iframe 中运行。在 Page 重新加载之前，所有更改均保存在内存中。

1. 在支持 Page UI 的宿主环境中的插件目录内运行 `lbp comp Page`，然后输入 `notifications`。
2. 将 [index.html](index.html) 复制到生成的 `components/pages/notifications.html` 并覆盖其内容。保留生成的 YAML 和 Python 文件。无需前端构建。
3. 运行或安装插件，从 WebUI 侧边栏打开 **Notifications（通知）**。切换宿主主题、用方向键切换选项卡，或保存更改后查看 **History（历史记录）**。

直接打开此文件不会加载宿主样式表或 Page SDK。可用类名参见 [Page UI 参考文档](../../docs/en/plugin/dev/components/page.mdx#page-ui)。

| 浅色主题 | 窄屏深色主题 |
| --- | --- |
| ![两个字段并排显示的通知表单](light.png) | ![相同字段在窄窗口中纵向堆叠](dark-narrow.png) |
