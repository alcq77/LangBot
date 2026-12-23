# DeerFlow Agent

> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

凭据及服务商标识是不透明的值：`api-key`、`auth-header`、`assistant-id` 及 `model-name` 保留显式空白与空值。
非空的 `auth-header` 优先于 Bearer `api-key`。字符串、布尔或整数类型无效时，仅返回含字段名的配置错误，而不是替换错误值。

## 聊天中的文件收发

LangBot 将本条消息获准读取的附件原件上传到 DeerFlow 线程，将上传 API 返回的虚拟路径提供给 Agent。
为了回传文件，Agent 必须对 `/mnt/user-data/outputs/` 下的文件调用 `present_files`。
Runner 读取本次运行中的成功工具更新。线程内原有产物、文本中提及的文件和失败的工具调用都不会选中文件。

Host 授予本轮文件回传的权限时，默认启用文件回传。将 `output-files-enabled` 设置为 false，可独立于输入附件关闭文件回传。文件传输需要支持上述 API 的 SDK 及服务版本。

## 概览

以 LangBot Runner 方式运行 DeerFlow LangGraph 智能体。

## 软件包信息

- **运行器 ID**: `plugin:langbot-team/DeerFlowAgent/default`
- **版本**: `0.1.2`
- **仓库**: [https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/deerflow-agent](https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/deerflow-agent)

## 能力

- **已启用**：`streaming`、`multimodal input`
- **未声明**：`tool calling`、`knowledge retrieval`、`interrupt`

## 配置

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `api-base` | `string` | 是 | `http://127.0.0.1:2026` |
| `api-key` | `secret` | 否 | 空 |
| `auth-header` | `secret` | 否 | 空 |
| `assistant-id` | `string` | 是 | `lead_agent` |
| `advanced-settings` | `boolean` | 否 | false |
| `model-name` | `string` | 否 | 空 |
| `thinking-enabled` | `boolean` | 否 | false |
| `plan-mode` | `boolean` | 否 | false |
| `subagent-enabled` | `boolean` | 否 | false |
| `max-concurrent-subagents` | `integer` | 否 | `3` |
| `timeout` | `integer` | 否 | `300` |
| `recursion-limit` | `integer` | 否 | `1000` |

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
