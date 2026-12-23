# WeKnora Agent

> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

`agent-id` 在两种模式下均为可选项。未设置时，`chat` 使用 `builtin-quick-answer`，
`agent` 使用 `builtin-smart-reasoning`；显式空值会省略服务商 ID。绝不替换明确保存的 ID。
`knowledge-base-ids` 在两种模式下均表示远端 WeKnora ID，而非 LangBot 知识库 UUID。

## 聊天中的文件收发

Agent 与知识聊天均在当前请求中传送已授权的附件原件。支持的图片使用 WeKnora 的内联图片字段，
文档则使用内联文档字段（最多五份）。在 Agent 模式下，生成文件于助手运行完成后到达；
LangBot 根据会话、助手消息及产物序号下载文件。回答中的知识引用和链接仍然是正常回复的一部分。

Host 授予本轮文件回传的权限时，默认启用文件回传。将 `output-files-enabled` 设置为 false，可独立于输入附件关闭文件回传。文件传输需要支持上述 API 的 SDK 及服务版本。

## 概览

以 LangBot Runner 方式运行 WeKnora 智能体或知识库聊天应用。

## 软件包信息

- **运行器 ID**: `plugin:langbot-team/WeKnoraAgent/default`
- **版本**: `0.1.2`
- **仓库**: [https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/weknora-agent](https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/weknora-agent)

## 能力

- **已启用**：`streaming`
- **未声明**：`tool calling`、`knowledge retrieval`、`multimodal input`、`interrupt`

## 配置

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `base-url` | `string` | 是 | `http://localhost:8080/api/v1` |
| `api-key` | `secret` | 是 | 空 |
| `app-type` | `select` | 是 | `agent` |
| `agent-id` | `string` | 否 | `chat`: `builtin-quick-answer`; `agent`: `builtin-smart-reasoning` |
| `knowledge-base-ids` | `array[string]` | 否 | `[]` |
| `web-search-enabled` | `boolean` | 否 | false |
| `advanced-settings` | `boolean` | 否 | false |
| `timeout` | `integer` | 否 | `120` |
| `base-prompt` | `string` | 否 | `请回答用户的问题。` |

## Host 权限

- **`storage`**：`plugin`

## 安装与使用

1. 从 LangBot 插件市场安装插件。
2. 在流水线 Runner 选择器中选择下文所列的运行器 ID。
3. 按配置表填写连接设置，将凭据保存于管理界面的密钥字段。

## 安全与限制

- Runner 只能使用当前运行已获得授权的 LangBot 资源。
- 可用性、模型能力及速率限制取决于外部服务。
- 高级行为及产品特定限制参见软件包根目录中的完整中文 README。

## SDK 0.6.1 共享运行时候选版本

升级之前，请参见[共享运行时边界及升级说明](SHARED_RUNTIME.md)。
