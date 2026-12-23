# Claude Code Agent

## 概述

将 Claude Code CLI 作为 LangBot Runner 运行。

## 定时任务

收到 Host 调度器事件（`schedule.triggered`）时，Runner 将任务及其作者作为当前用户级轮次数据发送。
该事件不授予额外工具或权限。内部任务只要求交付结果。调度器允许静默回复时，模型可以返回 `[NO_REPLY]`。安排无人值守工作前，审核执行账户及 Workspace。

此构建要求 `langbot-plugin>=0.7.37,<0.8`。使用此检出版本的 Core、Plugin Runtime 与 SDK。
Runtime 在加载 Runner 前拒绝不兼容的包。参考资料作为不可信数据随当前用户轮次传入。
外部客户端可能将其保留在会话历史中。对于不得共享历史的参与者，使用独立会话。

## 软件包信息

- **Runner ID**：`plugin:langbot-team/ClaudeCodeAgent/default`
- **版本**：`0.1.17`
- **仓库**：[https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/claude-code-agent](https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/claude-code-agent)

## 能力

- **已启用**：`streaming`、`tool calling`、`knowledge retrieval`、`steering`
- **未声明**：`multimodal input`、`interrupt`

## 配置

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `daemon-enabled` | `boolean` | 否 | false |
| `daemon-host` | `string` | 否 | `127.0.0.1` |
| `daemon-port` | `integer` | 否 | `8767` |
| `daemon-token` | `secret` | 否 | 空 |
| `location` | `select` | 是 | `local` |
| `workspace` | `string` | 否 | 空 |
| `advanced-settings` | `boolean` | 否 | false |
| `command` | `string` | 否 | `claude` |
| `args-json` | `string` | 否 | `[]` |
| `env-json` | `string` | 否 | `{}` |
| `ssh-target` | `string` | 否 | 空 |
| `ssh-port` | `integer` | 否 | `22` |
| `daemon-id` | `string` | 否 | 空 |
| `timeout` | `integer` | 否 | `300` |
| `streaming` | `boolean` | 否 | true |
| `reuse-session` | `boolean` | 否 | true |
| `dangerously-skip-permissions` | `boolean` | 否 | true |
| `knowledge-bases` | `knowledge-base-multi-selector` | 否 | `[]` |
| `langbot-assets-enabled` | `boolean` | 否 | true |
| `local-output-files-enabled` | `boolean` | 否 | true |
| `mcp-bridge-transport` | `select` | 否 | `auto` |
| `mcp-servers-json` | `string` | 否 | `[]` |

## 本机模式文件

启用 LangBot 工具，且当前运行已获附件读取授权时，Claude 在配置的 Workspace 中接收原始文件路径。仅包含附件的消息也能处理。

运行能够交付文件时，Claude 接收独立的输出目录及 `deliver_output_file` 工具。
可让它将文件写入该目录，并按文件名选取。仅在运行成功时返回已选文件。
将 `local-output-files-enabled` 设为 false 可禁用文件返回，同时继续接收附件。
这些本机文件功能要求 SDK 支持，适用于 `location=local`。

## Host 权限

- **`tools`**：`detail`、`call`
- **`knowledge_bases`**：`retrieve`
- **`history`**：`page`

## 安装与使用

1. 从 LangBot 插件市场安装插件。
2. 在流水线 Runner 选择器中选择下述 Runner ID。
3. 按表格填写连接设置，并在管理 UI 的机密字段中存放凭据。

## 安全性与限制

- Runner 只能使用当前运行获授权的 LangBot 资源。
- 默认情况下，Claude Code 以 `--dangerously-skip-permissions` 运行，因为 LangBot 尚未暴露交互式审批流程。仅在可信工作区及受限操作系统账户下使用。将 `dangerously-skip-permissions` 设为 false 可恢复 Claude Code 正常权限检查。
- 可用性、模型能力及速率限制取决于外部服务。
- 翻译后的指南参见 `readme/` 下的本地化 README。

- 跟进消息在轮次之间注入，而非 token 输出过程中。
- 当前跟进轮次只携带文本；尚不转发跟进中的附件。
- Steering 仅在运行具有会话范围时适用；否则 Runner 透明回退为单轮执行。

## 结构化交互

Runner 通过运行范围内的 LangBot MCP bridge 暴露真实 MCP 工具 `ask_user_question`。
其标准 Claude `tool_use` 事件转换为一次 LangBot `request_interaction` 调用。
调用等待用户提交卡片，并在同一 AgentRun 中将全部表单值返回 MCP 工具。
交互待处理期间 CLI 进程保持活跃。

<a id="shared-worker-candidate--daemon-upgrade"></a>

## 共享 worker 候选 / daemon 升级

在专用 worker 中运行该插件。
这是候选版本，并非证书或真实服务商执行的证据。本机、远程 SSH 及 daemon 模式仍可用。
原生子进程使用 worker 的 nsjail/cgroup 策略，而非独立 Box 受管理进程配额。

- 共享原生模式默认使用 **`/data/workspace`**，即安装私有的可写目录。显式原生路径必须在隔离环境中存在并可写；`/plugin` 为只读。专用/OSS 默认值保持不变。
- 共享 daemon 监听器要求**每个安装使用不同的随机令牌**（至少 32 字符、至少 12 种不同字符；通过 `python -c 'import secrets; print(secrets.token_urlsafe(32))'` 生成）。
  长度检查无法证明随机性或跨安装唯一性：应配置不同密钥，不复用示例/配置默认值。
  worker 之间共享回环地址。为每个安装分配唯一的显式 `daemon-port`，并配置远程客户端 TLS 路由；端口冲突时失败且给出配置指引。
- 在目标上升级此确切插件版本的 **`daemon.py` 及整个 `pkg/` 目录**。在 daemon 环境安装其 `requirements.txt`，并在切换插件前升级 Plugin Runtime SDK。两端必须支持 SDK 的 `coding-relay-v1` 协议。
- daemon ID 不能代替已连接套接字。作业/事件/MCP/结束操作属于已接受的套接字连接代次。取消时撤销运行工具，并等待客户端进程组清理后确认，否则隔离该 daemon。断连将在任何重连前取消并等待客户端作业结束。
- 未解决的共享作业在 `/data/.coding-relay-v1/<runner-prefix>/` 下保留 `.pending` 标记；worker 重启**不会**清除它们。运维人员移除标记并重连之前，应停止及验证该目标上的所有远程作业。绝不要通过重命名目标绕过隔离。已分发 MCP/SSH/上游副作用不会因取消而回滚。
- 远程 SSH/daemon 账户是**可信执行目标**，而非独立租户沙箱。终止本地 SSH 不能证明远端进程树已退出；使用受控目标并在复用前验证远端静止状态。POSIX 清理覆盖仍处于启动的进程组内的后代进程；故意分离的进程需要由目标所有者清理。
- 在隔离环境可见的位置安装经过审核的 CLI/SSH 二进制，并配置安装拥有的凭据。这些属功能先决条件，与认证、签名及双 Workspace 真实验收分离。不要为满足这些条件而放宽全局 Box 策略或使用未经审核的自动安装器。
