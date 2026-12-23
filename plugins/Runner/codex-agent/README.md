# Codex Agent

## 概览

将 Codex CLI 作为 LangBot Runner 运行。

## 定时任务

对于 Host 调度器事件（`schedule.triggered`），Runner 将任务及其作者作为用户级轮次数据发送。
该事件不授予额外工具或权限。内部分配只要求交付物。
当调度器允许静默回复时，模型可返回 `[NO_REPLY]`。
安排无人值守工作前检查执行账户及 Workspace。
本地线程管理需要获授权的私聊，并拒绝定时事件。

此构建需要 `langbot-plugin>=0.7.37,<0.8`。
使用同一检出版本的 Core、Plugin Runtime 和 SDK。
Runtime 在加载 Runner 前拒绝不兼容的软件包。
引用作为当前用户轮次中的不可信数据到达。
外部客户端可能将其保留在会话历史中。
对于不得共享历史的参与者，使用独立会话。

## 软件包信息

- **Runner ID**：`plugin:langbot-team/CodexAgent/default`
- **版本**：`0.1.25`
- **仓库**：[https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/codex-agent](https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/codex-agent)

## 能力

- **启用**：`streaming`（流式）、`tool calling`（工具调用）、`knowledge retrieval`（知识检索）、`steering`（引导）
- **未声明**：`multimodal input`（多模态输入）、`interrupt`（中断）

## 配置

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `daemon-enabled` | `boolean` | 否 | false |
| `daemon-host` | `string` | 否 | `127.0.0.1` |
| `daemon-port` | `integer` | 否 | `8768` |
| `daemon-token` | `secret` | 否 | 空 |
| `location` | `select` | 是 | `local` |
| `workspace` | `string` | 否 | 空 |
| `model` | `string` | 否 | 空（Codex 配置） |
| `reasoning-effort` | `select` | 否 | `inherit` |
| `session-prompt` | `text` | 否 | 空 |
| `advanced-settings` | `boolean` | 否 | false |
| `command` | `string` | 否 | `codex` |
| `args-json` | `string` | 否 | `[]` |
| `env-json` | `string` | 否 | `{}` |
| `ssh-target` | `string` | 否 | 空 |
| `ssh-port` | `integer` | 否 | `22` |
| `daemon-id` | `string` | 否 | 空 |
| `timeout` | `integer` | 否 | `1800` |
| `streaming` | `boolean` | 否 | true |
| `reuse-session` | `boolean` | 否 | true |
| `desktop-owners-json` | `string` | 否 | `""` |
| `desktop-queue` | `boolean` | 否 | false |
| `approval-policy` | `select` | 否 | `never` |
| `sandbox-mode` | `select` | 否 | `danger-full-access` |
| `knowledge-bases` | `knowledge-base-multi-selector` | 否 | `[]` |
| `langbot-assets-enabled` | `boolean` | 否 | true |
| `local-output-files-enabled` | `boolean` | 否 | false |
| `mcp-bridge-transport` | `select` | 否 | `auto` |
| `mcp-servers-json` | `string` | 否 | `[]` |

## Host 权限

- **`tools`**：`detail`、`call`
- **`knowledge_bases`**：`retrieve`
- **`history`**：`page`

## 安装与使用

1. 从 LangBot 插件市场安装插件。
2. 在 Pipeline Runner 选择器中选择下列 Runner ID。
3. 根据表格填写连接设置，并将凭据保存在管理界面的秘密字段中。

## 安全与限制

- 默认配置以 `approvalPolicy=never` 及 `sandbox=danger-full-access` 启动 Codex，
  不等待交互式批准。仅在可信 Workspace 且操作系统账户受限时使用默认配置。
- Runner 只能使用为当前运行授权的 LangBot 资源。
- 可用性、模型能力及速率限制取决于外部服务。
- 高级行为及产品专属限制详见软件包根目录的完整中文 README。

## 结构化交互

Runner 注册真实 Codex app-server 动态工具 `ask_user_question`，
也接受 Codex 原生 `item/tool/requestUserInput` 请求。
两者均转换为 LangBot 的 Provider 无关 `request_interaction` 调用，
因此飞书、钉钉等投递适配器可渲染相同字段和操作。

调用等待用户提交，并在同一个 AgentRun 中将全部表单值返回 app-server 工具。
交互待处理期间，app-server 进程保持活跃。

Codex app-server 的命令执行及文件变更审批请求也转换为仅包含操作的确认卡片。
用户决定期间，前一轮次被取消。批准恢复同一线程并仅授予一次匹配的重试；
不同命令或文件变更需要新批准。


<a id="shared-worker-candidate--daemon-upgrade"></a>

## 共享 worker 候选 / daemon 升级

在独占 worker 上运行此插件。
这是候选，而非证书或供应商执行证据。local、remote-SSH 和 daemon 模式仍可用。
原生子进程使用 worker 的 nsjail/cgroup 策略，而非独立 Box 托管进程额度。

- 共享原生模式默认为 **`/data/workspace`**，安装私有可写目录。
  显式原生路径必须存在于 jail 内且可写；`/plugin` 只读。独占/OSS 默认值不变。
- 共享 daemon 监听器要求**每安装不同的随机令牌**（至少 32 字符、至少 12 个不同字符；
  使用 `python -c 'import secrets; print(secrets.token_urlsafe(32))'` 生成）。
  长度检查无法证明随机性或跨安装唯一性：配置唯一秘密，不要复用示例/配置默认值。
  环回地址在 worker 间共享。为每个安装分配唯一显式 `daemon-port` 并为远程客户端配置 TLS 路由；
  端口冲突以配置指导提示失败。
- 在目标端升级此准确插件版本的 **`daemon.py` 及其整个 `pkg/` 目录**。
  在 daemon 环境安装其 `requirements.txt` 并在切换插件前升级 Plugin Runtime SDK。
  两端必须支持 SDK 的 `coding-relay-v1` 协议。
- daemon ID 不能替代已连接套接字。任务/事件/MCP/完成属于已接受的套接字实例。
  取消撤销运行工具并等待客户端进程组清理后确认，否则隔离该 daemon。
  断开连接会在任何重连前取消并等待客户端任务。
- 未解决的共享任务在 `/data/.coding-relay-v1/<runner-prefix>/` 下保留 `.pending` 标记；
  worker 重启**不会**清除它们。
  运维人员移除标记并重连之前，停止并验证该目标上的所有远程任务。
  绝不重命名目标以绕过隔离。
  取消不会回滚已分派的 MCP/SSH/上游副作用。
- 远程 SSH/daemon 账户为**可信执行目标**，而非独立租户沙箱。
  终止本地 SSH 不能证明远程进程树退出；使用受控目标并在复用前验证远程任务已完全停止。
  POSIX 清理覆盖仍位于启动进程组内的后代进程；刻意脱离的进程需要目标所有者清理。
- 将审查过的 CLI/SSH 二进制文件安装至 jail 可见位置，并配置安装所有的凭据。
  这些是功能前置条件，与认证、签名及双 Workspace 实时验收独立。
  不要放宽全局 Box 策略或使用未经审查的自动安装器来满足这些条件。

Codex 将认证及恢复文件保留于安装自己的 `$HOME/.codex`（或显式配置的 `CODEX_HOME`）。
每次运行的 MCP 配置保持独立；持久会话/认证有意在轮次间保持可用。
对同一恢复会话的并发写入通过其共享会话目录中的 POSIX 文件锁串行化。
不同账户/会话 ID 保持独立。
这是安装内的连续性，而非声称共享外部账户的 Agent 配置属于不同安全租户。

## 附件

使用 `location=local` 时，当前及被引用消息的附件写入 `<workspace>/.langbot-attachments/`，Codex 收到其路径。
在支持分块附件读取的 LangBot 版本上文件最大 100 MiB，旧版最大 10 MiB。
最多保留 7 天；超过 2 GiB 时优先移除较旧文件。
`remote-ssh` 和 `daemon` 不传输文件。

在受信任或操作系统隔离的 Workspace 中，使用 `location: local` 及默认资源桥接，
当 SDK、Host 和运行回复授权支持投递时 Codex 可以返回文件。
要求其将 `summary.xlsx` 保存至运行输出目录，并通过 `deliver_output_file` 选中。
成功时投递选中文件。限额为每文件 10 MiB、每次运行 100 个文件或 50 MiB。
设置 `local-output-files-enabled: false` 禁用投递。
共享操作系统账户的进程保有该账户的文件系统访问权。
相互不信任的 Workspace 使用不同账户或容器。

Runner 仅在临时运行配置中预批准其内置 MCP 服务器上的 `deliver_output_file`。
这与 Codex 的 `approval-policy: never` 一起工作。
操作员配置的端点、工具策略及项目覆盖保留自身审批规则。

## 会话提示词

`session-prompt` 在每个新 Codex 会话开始时、首条用户消息之前作为 Codex 开发者指令添加。
恢复会话保留开始时的提示词，故更改提示词只适用于新会话。

## 私有桌面线程

仅用于**独占本地安装上的一个可信所有者**。
每个获准账户能够列出及继续本地用户的项目，包括配置 Workspace 之外的线程。
应用原线程的工作目录及本地客户端权限。
保持机器人的私聊允许列表启用，绝不将此模式暴露给共享账户。

1. 使用带本地 Runner 且 Codex CLI 已登录的 Chat 或 Agent。
   CLI 必须支持实验性线程列表、轮次、队列及设置 API。
   此模式直接使用安装已有 `CODEX_HOME`。启用前对您的 CLI 版本测试。
2. 启用会话复用。模型留空，将推理强度、沙箱及审批策略设为 `inherit`，
   禁用 LangBot 资产并留空额外 MCP 服务器。桌面模式不注入每运行资源桥接。
   禁用聚合，每次发送一条消息。
3. 在高级设置中，将 `desktop-owners-json` 设为映射每个机器人 UUID 到其所有者私聊发送者 ID 的 JSON 对象，
   例如 `{"bot-uuid":"sender-id"}`。留空保留正常 Runner 行为。
   启用期间 Runner 拒绝其他身份、群聊及缺少私聊会话身份的请求。
4. 可选：当另一客户端持有空闲线程时，启用 `desktop-queue` 交接普通文本。
   该客户端处理权限和批准。若领取或完成不确定，重发前检查原线程。设置变更不能排队。

每条指令作为独立文本消息发送。使用兼容的 Host 和 SDK 时，在机器人策略中启用插件，并使用 `/help` 中显示的指令。
Host 检查指令权限，在对应内置指令启用时委派 `/new`（别名 `/reset`）和 `/model`。
忙碌回复表示输入未应用。当前任务完成后重试。

不带会话控制的较早 Host 在 Runner 内解析指令。仅在此情况下使用 `/codex model` 或 `/codex new`，
以避免与内置指令冲突。这些别名在托管轮次中被拒绝。

| 指令 | 效果 |
| --- | --- |
| `/sessions [words] [--page N]` | 搜索标题和工作目录。最新页最多八个编号条目，有效期 30 分钟。 |
| `/resume 2` 或 `/resume <thread ID>` | 选择已有线程供下一条消息使用。 |
| `/current`、`/back`、`/new` | 检查选择、返回前一线程或在下一条消息时新建。 |
| `/models`、`/model [ID]` | 列出可用模型、检查设置或更改所选线程的模型。 |
| `/effort [level]`、`/fast [on\|off]` | 读取或设置推理强度及 Fast 模式。Fast 可增加用量。 |

例如，发送 `/sessions`，等待列表，再发送 `/resume 2`。确认后，`/effort` 列出该模型的可用强度级别。
若支持，发送 `/effort high`，然后发送下一任务。两者均使用第二个线程。
Fast 仅在提供优先级 tier 的模型的帮助中显示。

选择属于 LangBot 会话。设置属于选定线程，跨客户端生效。
恢复失败时停止请求。无法读取 Fast 的已记录层级时显示为未知。
关闭集成时，先清空所有者字段并启动新 LangBot 会话，再改变可访问机器人的人员。
