---
name: langbot-plugin-dev
description: 开发、调试、测试及发布 LangBot 插件。用于创建或修复 LangBot 插件或 plugins/ 下的官方插件、选择组件类型（EventListener、Command、Tool、Runner、KnowledgeEngine、KnowledgeRetriever、Parser、Page、Webhook）、在插件中接收外部 webhook 或推送、从插件调用 Workspace API、平台 API 或执行 API、持久化插件数据（使用存储 API，绝不使用文件系统）、声明插件权限、使用 lbp run 调试或发布至 LangBot Space。触发短语为 "langbot plugin"、"lbp"、"plugin permissions"、"workspace api"、"call_platform_api"、"plugin debug"。
---

# LangBot 插件开发

## 权威资料来源

| 需求 | 位置 |
| --- | --- |
| 作者文档（权威） | `docs/en/plugin/dev/`（也有 `zh`、`ja`）：`tutor`、`basic-info`、`directory-structure`、`permissions`、`components/*`、`apis/*`、`publish/*` |
| SDK、`lbp` CLI、Plugin Runtime | LangBot 仓库中的 `sdk/`（`langbot_plugin`，PyPI `langbot-plugin`）；发布规则位于 `sdk/RELEASING.md` |
| 可运行示例 | LangBot 仓库中的 `plugins/`，由 `plugins/catalog.json` 索引；最小示例：`plugins/misc/HelloPlugin`；完整 Runner：`plugins/Runner/LocalAgent` |
| 官方插件规则 | `plugins/AGENTS.md`、`plugins/RELEASING.md` |
| Runtime 调试 | `docs/en/develop/plugin-runtime.mdx` |

编写代码前阅读对应文档页面；不要猜测 SDK 签名。

## 组件

在 `manifest.yaml` 的 `spec.components` 中声明组件；
每个组件都有 `.yaml`（元数据）和 `.py`（实现）。
各类型文档位于 `docs/en/plugin/dev/components/`：

- `EventListener`：聊天事件钩子。在机器人或路由上启用插件，而非 Chat 工具列表。
  指令顺序与流式限制参见[消息生命周期](references/sdk-pitfalls.md#chat-event-hooks)。
- `Command`：`/command` 处理函数。`Tool`：LLM 函数调用工具。
- `Runner`：Agent runner/事件处理器（参见 LocalAgent 等 `plugins/Runner/*`）。
- `KnowledgeEngine`、`KnowledgeRetriever`、`Parser`：RAG 后端、检索和文档解析。
- `Page`：插件提供的 WebUI 页面。
- `Webhook`：用于外部系统推送的公开 HTTP URL，例如主动向用户发消息。
  URL 不需要登录，因此 `handle()` 必须验证调用者（令牌或针对 `request.body` 的 HMAC）。
  不要从插件开放端口或为此使用 `page-api`。见 `components/webhook.mdx`；
  `references/testing.md` 涵盖本地调用。

## API 接口范围

| 接口 | 调用 | 文档 |
| --- | --- | --- |
| 通用插件 API（模型、存储、机器人、消息） | `self.plugin.invoke_llm(...)`、`self.plugin.send_message(...)` 等 | `apis/common.mdx`、`apis/messages.mdx`、`apis/llm-requests.mdx` |
| 聊天事件上下文 | `event_context.reply(...)`、`prevent_default()` | `apis/pipeline-events.mdx` |
| 平台 API | `self.plugin.call_platform_api(bot_uuid, action, params)`；优先标准操作，适配器专属操作通过 `action="call_platform_api"` | `apis/platform.mdx` |
| Workspace API（统一 API） | `self.plugin.workspace.<domain>.<op>(...)` 或 `self.plugin.workspace.call("<op.id>", ...)`；Runner 使用 `ctx.api.workspace` | `apis/workspace.mdx` |
| Runner 上下文 | `ctx.api`、`ctx.resources` | `apis/agent-run.mdx`、`components/runner.mdx` |

Workspace API 规则：

- 操作与 LangBot HTTP API、MCP 及 Workspace 助手共享 ID（例如 `pipeline.list`、`knowledge.base.retrieve`）。
  完整列表及风险级别位于 `apis/workspace.mdx`；
  `await self.plugin.workspace.list()` 在运行时返回授予该安装的操作。
- 调用返回 `{"ok": True, "result": ...}` 或 `{"ok": False, "error": {"code": ...}}`；
  检查 `ok`。将 `permission_denied` 视为预期情况，并解释缺失项。
- 向模型提供 Workspace 操作的 Runner 必须仅提供 `ctx.resources.workspace_operations`；
  为空时不提供任何操作。

## 持久化

插件不得将需要保留的数据写入文件系统：
不能写入插件目录、`data/` 或工作目录，也不能自行管理 SQLite/JSON 存储。
Plugin Runtime 的磁盘不持久（升级或重新安装时插件目录被替换，Runtime 可能位于不同容器或主机），
且本地文件不按 Workspace 隔离，也没有备份。所有需要持久化的数据均通过 API 存入 Core 持久化数据库：

- 插件私有状态：`self.plugin.set_plugin_storage` / `get_plugin_storage` / `get_plugin_storage_keys` / `delete_plugin_storage`
  （能力 `storage.plugin`）。
- 插件间共享数据：对应的 `*_workspace_storage`（能力 `storage.workspace`）。
- Runner 状态：`ctx.state_get` / `ctx.state_set`，作用域为 `conversation`、`actor`、`subject` 或 `runner`。
- 向量：`vector_upsert` / `vector_search` / `vector_delete`。用户上传的配置文件：`get_config_file`。

值为字节（自行序列化 JSON），默认每项限制为 10 MiB。
仅允许临时文件接触磁盘，通过 `tempfile` 创建，并在同一次调用内删除。
修复或审查插件时，将非临时路径上的 `open(..., "w")`、`Path.write_*`、`sqlite3`
及类似操作视为缺陷，并迁移至存储 API。详情见 `apis/common.mdx` 中的“Persistence Rules”。

## 生命周期、配置和后台工作

未经认证的插件（市场、GitHub、本地上传）以**独占**方式运行：每安装一个 worker 进程。
认证（`stateless-v1`）插件以**共享**方式运行。这决定允许的操作：

| | 独占（默认） | 共享（已认证） |
| --- | --- | --- |
| 在 `initialize()` 中调用 `get_config()` | 是（SDK >= 0.7.30 Runtime） | 无当前安装；在处理函数中读取配置 |
| 处理函数返回后，后台 `asyncio` 任务调用 `send_message` 等 | 是（SDK >= 0.7.30 Runtime） | 否：`Plugin invocation has ended` |
| 用户保存配置 | 插件重启，再次运行 `initialize()` | 下次调用带来新配置 |

- 轮询/定时推送：在 `initialize()` 中启动一个任务、保留其引用、每轮重新读取 `get_config()`、
  每轮 `try/except`，在末尾休眠。不要添加自己的重启或清理逻辑；任务随进程终止。
- 截止时间较短的 Webhook 调用方（Sentry：1 秒）：验证调用方，将发送作为后台任务启动，
  返回 `202`。已认证插件必须在返回前发送。
- Webhook URL 包含安装 UUID：重新安装时改变，故必须更新外部系统（含令牌查询参数）。
- 主动 `send_message` 受平台规则限制（QQ 官方机器人限制主动群消息）；
  依赖它之前，让用户发送一次测试推送。

可直接复制的示例：`references/sdk-pitfalls.md` 中的“Background work”；
作者文档：`apis/common.mdx`（“Background Tasks and Scheduled Pushes”）、
`components/webhook.mdx`、`../certified-plugins.mdx`。

## 权限

在插件 Manifest 的 `spec.permissions`（`workspace_operations` 和 `capabilities`）中声明安装权限。
请求最小权限；向确认成员标记高风险操作。
Runner 组件权限不接受 Workspace 操作授权。
空声明拒绝全局访问；缺少声明使用旧版兼容模式，永不授予 Workspace 操作。
新安装及升级新增权限需要成员在 WebUI 确认；API 密钥无法授权。
详情：`docs/en/plugin/dev/permissions.mdx`。

## 工作流程

```bash
lbp init MyPlugin        # scaffold (includes a GitHub release workflow)
cd MyPlugin
cp .env.example .env     # DEBUG_RUNTIME_WS_URL + PLUGIN_DEBUG_KEY from WebUI: Extensions -> Debug Info
lbp run                  # attach to a running LangBot's Plugin Runtime
lbp build                # package .lbpkg
lbp login && lbp publish # upload to LangBot Space as a draft
```

调试密钥按 Workspace 分配，每两小时轮换。
测试流量优先使用 Debug Chat 或 `references/testing.md` 中的 Chat WebSocket；
通过 `langbot-mcp-ops` Skill 驱动实例设置。

单仓库中的 Core 集成使用 [Runner 夹具](../../../tests/README.md#add-a-scenario)。
`qa_runner` 安装参考插件。要验证自己的插件，请求 `runner_client`，
安装其归档并确认发现后再覆盖真实入口。
在此 Host 验证之外保留插件自身测试及支持的 SDK 检查。

对于 `plugins/` 中的官方插件，保持各插件的依赖和测试独立，
使用 `python plugins/scripts/check_catalog.py --write` 重新生成 `plugins/catalog.json`，
绝不将插件依赖加入 Core。

## 市场 README 及国际化

- 根目录 `README.md` 必须为英语（LangBot Space 的默认及回退语言）。
- 其他语言存放于 `readme/README_{lang}.md`，对应 `zh_Hans`、`zh_Hant`、`ja_JP`、`th_TH`、`vi_VN`、`es_ES`、`ru_RU`。
- `manifest.yaml` 的 `metadata.label` / `metadata.description` 携带相同八种语言环境；
  `repository` 必须为有效 URL。市场从 Manifest 同步：
  编辑并重新发布，而非修补实时数据。

## 参考资料

- `references/sdk-pitfalls.md`：经验证的 SDK 易错点（MessageChain 迭代、`invoke_llm` 参数、
  `prevent_default` 与 `prevent_postorder`、组件 YAML 结构、导入路径）、
  Chat 事件表、配置字段类型、仅 EventListener 模式、后台轮询及 Webhook 推送示例。
- `references/testing.md`：Chat WebSocket 测试、群触发规则、重启时机及调试检查清单。
