# FAQ 管理器

通过 LangBot WebUI 中的可视化页面管理常见问题（FAQ），让 LLM 在对话中检索这些条目。

<a id="features"></a>

## 功能

- **Page 组件**：用于管理问答对的完整增删改查界面，可从侧边栏的 Plugin Pages（插件页面）进入。
- **Tool 组件**：`search_faq`，允许 LLM 按关键词搜索 FAQ 数据库，并将匹配条目返回给用户。
- **持久化存储**：FAQ 条目通过插件存储保存，重启后仍然保留。
- **国际化（i18n）**：管理页面支持英语、简体中文和日语。
- **深色模式**：页面自动适配 LangBot 的主题。

<a id="components"></a>

## 组件

| 组件 | 类型 | 说明 |
|-----------|------|-------------|
| `components/pages/manager/` | Page | FAQ 管理界面（新增、编辑、删除、搜索） |
| `components/tools/search_faq.py` | Tool | 对 FAQ 条目执行关键词搜索，供 LLM 调用 |
| `components/event_listener/default.py` | EventListener | 默认事件监听器（占位） |

<a id="usage"></a>

## 使用方法

1. 在 LangBot 中安装插件。
2. 打开侧边栏的 **Plugin Pages（插件页面）** 并选择 **FAQ Manager（FAQ 管理器）**。
3. 通过页面添加问答对。
4. 用户在对话中提问时，LLM 可以使用 `search_faq` 工具查找匹配的 FAQ 条目并据此作答。

条目按安装实例单独保存，因此插件可部署在共享工作进程上：参见 [SHARED_RUNTIME.md](SHARED_RUNTIME.md)。
