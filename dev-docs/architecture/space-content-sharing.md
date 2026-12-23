# 分享内容至 LangBot Space（LANG-439）

Core 允许成员将工作区内容分享到 LangBot Space，并使用 Space 提示词库。
Space 负责审查和发布，Core 只负责打包、脱敏和转发。

## Core 接口

`/api/v1/space-share/*`（`pkg/api/http/controller/groups/space_share.py`，
辅助函数位于 `pkg/api/http/service/space_share.py`）：

| 路由 | 作用 |
| --- | --- |
| `GET /context` | 已绑定的 LangBot 账户及创作者标识 |
| `GET /prompts/library`、`POST /prompts/library/<a>/<n>/use` | 代理 Space 公开提示词库 |
| `GET /prompts/favorites`、`PUT/DELETE /prompts/favorites/<a>/<n>` | 绑定账户的收藏（优先请求方成员，其次工作区所有者） |
| `POST /prompts/preview`、`POST /prompts` | 校验/提交提示词（`kind`：`messaging` 或 `agent`） |
| `GET /skills/<name>/preview`、`POST /skills/<name>` | 文件列表与凭据扫描/提交当前技能修订版 |
| `POST /mcp/<name>/preview`、`POST /mcp/<name>` | 脱敏的远程 MCP 配置/提交配置 |
| `GET /submissions` | 账户在 Space 上的内容提交记录 |

技能及 MCP 提交路由接受可选的 `icon`：最大 2 MB 的 PNG、JPEG、WebP 或 GIF 图片 base64 数据 URL。
Space 在提交获批后应用该图标；未提供图标时保留已有图标。提示词没有图标。

本地安装或从 GitHub 安装的插件复用 `/plugins/<a>/<n>/space-upload`；
分享的归档包是确切的已持久化安装制品（`PluginRuntimeConnector.get_installed_plugin_package`），
因此不应用覆盖设置或 GitHub 同步。

## 规则

- 凭据绝不会离开 Core。远程 MCP 请求头、URL 查询参数及路径段中疑似凭据的键或值转换为
  `${VAR}` 占位符，并在 `required_inputs` 中声明；最终扫描会拒绝仍然疑似密钥的内容。
  stdio MCP 服务器无法分享（第一阶段）。
- 提示词及技能会扫描凭据（阻断）及个人/内部数据（需要 `acknowledge_warnings`）。
- 具有 `required_inputs` 的市场 MCP 安装创建后默认禁用；
  `GET /api/v1/mcp/servers/<name>` 报告 `unfilled_inputs`（仅名称），让 WebUI 可以要求填写值。
- 只有表单传入 `systemContext.prompt_library_kind`（流水线为 `messaging`，Agent 为 `agent`）时，
  提示词编辑器才显示资源库/分享工具栏。

## Space 契约

`POST /api/v1/marketplace/content-submissions`（multipart `item_type`、包含 `payload` 的
`metadata` JSON、可选技能 `file`、可选 `icon` 图片）。
Space 再次校验并保存制品，通过插件审查 Webhook 分发 `content-review-request-v1`。
判定结果为由插件审查方密钥签名的 `content-review-verdict-v1`。
通过审查的提示词立即发布；技能/MCP 由白名单中的提交者提交时发布，或在管理员批准后发布；
未通过审查时拒绝，并提供报告概要。详细信息参见 langbot-space 仓库。
