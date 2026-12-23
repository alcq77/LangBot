# ACP Runner

`acp-agent-runner` 将兼容 Agent Client Protocol 的 Agent 进程作为 LangBot Runner 运行。

它是一个轻量运行时适配器：

- LangBot 仍作为控制面。
- 插件通过 stdio 启动 ACP 服务端，例如 `npx -y @zed-industries/codex-acp`、`npx -y @agentclientprotocol/claude-agent-acp@0.62.0`、`opencode acp` 或 `npx -y @google/gemini-cli --acp`。
- daemon 模式下，用户侧的 `langbot-runner-daemon` 向外连接插件，在用户机器上启动 ACP 进程。
- 插件使用 ACP JSON-RPC：`initialize`、`session/new`、`session/load` 或 `session/resume` 以及 `session/prompt`。
- ACP `session/update` 文本块流式返回 LangBot。
- 当选定 ACP Runtime 声明匹配的提示词能力时，LangBot 多模态输入映射为 ACP 提示词内容块。
- LangBot 工具、知识库和历史通过 SDK 所有的运行作用域 MCP 桥暴露。
- `!new` 为任意位置重置当前 ACP 绑定。daemon 模式中，当 ACP 客户端声明所需会话能力时，还提供 `!list`、`!sessions`、`!switch` 和 `!delete`。`!stop` 使用 Host 通用 Runner 取消契约。

## 定时任务

对于 Host 调度器事件（`schedule.triggered`），Runner 将任务及其作者作为用户级轮次数据发送。事件不会授予额外工具或权限。内部任务分配只要求交付物。调度器允许静默回复时，模型可返回 `[NO_REPLY]`。安排无人值守工作之前审查执行账号及 Workspace。

此构建要求 `langbot-plugin>=0.7.37,<0.8`。使用同一 checkout 的 Core、Plugin Runtime 及 SDK。Runtime 在加载 Runner 前拒绝不兼容软件包。引用作为不可信数据进入当前用户轮次。外部客户端可能在其对话历史中保留这些引用。对于不得共享历史的参与者，使用独立会话。

对于含引用的轮次，ACP 忽略由 `!switch` 作出的选择，使用绑定到当前 Host 对话的会话，或启动新会话。设置 `reuse-session=false` 可在普通运行中使用新会话。检查点恢复遵循原始运行。

## Runner ID

`plugin:langbot-team/ACPAgentRunner/default`

## 配置

常见本地示例：

```text
provider = claude-code
location = local
workspace = /path/to/workspace
```

```text
provider = codex
location = local
workspace = /path/to/workspace
```

对于自定义 ACP 命令，设置 `provider=custom` 及 `acp-command`，例如：

```text
provider = custom
location = local
workspace = /path/to/workspace
acp-command = opencode acp
```

对于处于 NAT 后的用户工作站，启用插件 daemon hub 并运行用户侧 daemon：

```text
# Plugin config
daemon-enabled = true
daemon-host = 0.0.0.0
daemon-port = 8766
daemon-token = <shared-token>
```

```bash
cd acp-agent-runner
python daemon.py \
  --url ws://<langbot-public-host>:8766 \
  --daemon-id alice-laptop \
  --token <shared-token>
```

然后配置 Runner：

```text
provider = codex
location = daemon
daemon-id = alice-laptop
workspace = /Users/alice/project
```

自定义模式用于未内置的 ACP stdio 命令，或适用于接受特定 Runtime 的 ACP 会话恢复能力较弱/没有恢复能力的用户：

```text
provider = custom
location = local
workspace = /path/to/workspace
acp-command = kimi acp
```

```text
provider = custom
location = local
workspace = /path/to/workspace
acp-command = agent acp
```

```text
provider = custom
location = local
workspace = /path/to/workspace
acp-command = goose acp
```

`acp-command` 必须启动 ACP JSON-RPC stdio 服务端，而非仅交互式 CLI。
Runner 仍调用 `initialize`；存在已存储会话 ID 且 Runtime 声明相应能力时，随后调用
`session/resume` 或 `session/load`，否则调用 `session/new`。
设置 `reuse-session=false` 以强制每次运行开启新 ACP 会话：

```text
provider = custom
location = local
workspace = /path/to/workspace
acp-command = kimi acp
reuse-session = false
```

实用选项：

- `provider`：内置 ACP 启动预设。当前预设仅限于声明 `loadSession` 或 `sessionCapabilities.resume` 且无已知公开跨进程恢复阻塞问题的 ACP Runtime。其他情况使用 `custom`。
- `location`：`local`、`remote-ssh` 或 `daemon`。
- `workspace`：Agent 工作区目录。在 `remote-ssh` 和 `daemon` 模式下，该路径位于远程/用户机器。
- `advanced-settings`：显示桥接、超时、会话及进程调整控件。仅改变表单可见性。
- `ssh-target`：`remote-ssh` 的 SSH 目标，例如 `yhh@101.34.71.12`。
- `ssh-port`：SSH 端口。默认 `22`。
- `ssh-identity-file`：LangBot Host 上的可选私钥路径。
- `daemon-id`：用于 `location=daemon` 的已连接用户侧 Runner daemon 的稳定 ID。
- `daemon-connect-timeout`：等待选定 daemon 上线的秒数。
- `acp-command`：可选命令覆盖。仅在 `provider=custom` 时必填。
- `env-json`：合并到进程环境的 JSON 对象。
- `reuse-session`：ACP Agent 支持 `session/resume` 或 `session/load` 时，持久化并复用 `external.acp_session_id`。
- `knowledge-bases`：选取此 Runner 获授权检索的 LangBot 知识库。
- `langbot-assets-enabled`：将 LangBot 运行作用域 MCP 桥注入 ACP `mcpServers`。
- `langbot-assets-mode`：`auto`、`ephemeral` 或 `gateway`。`auto` 当前保留现有每运行桥接行为；`gateway` 在 SDK 所有的长期 HTTP MCP 网关中注册运行。
- `langbot-assets-gateway-port`：`langbot-assets-mode=gateway` 的可选固定端口。当 Dify 等其他平台需要注册网关 URL 时，使用固定端口。
- `langbot-assets-gateway-public-url`：可选外部可访问 MCP URL，例如 `https://example.com/mcp`。

无头 ACP 权限请求默认以 `allow_once` 回复。
LangBot 尚未为这些请求暴露交互式审批 UI。

## 会话管理命令

`!list`、`!sessions`、`!switch` 和 `!delete` 的目标为 `location=daemon`，并要求 daemon 侧 ACP Runtime 声明相应会话能力。`!new` 仅重置 ACPAgentRunner 绑定，适用于所有位置。这些是 ACPAgentRunner 特性，而非通用 Runner 命令契约。命令状态使用重置后仍稳定的 IM 会话身份，因此私聊与群组对话保持隔离，Host 上下文重置不会丢失已选会话。如果需要 `env-json`，应改在 daemon 进程中配置这些变量；daemon 会话控制命令不在插件存储中持久化环境值。

| 命令 | 行为 |
| --- | --- |
| `!new` | 清除当前绑定。下一条普通消息创建新 ACP 会话，同时旧会话仍可使用 |
| `!list` / `!sessions` | 列出配置的 daemon 工作区中的 ACP 会话 |
| `!switch <number or session ID>` | 选择现有会话供下次 `session/load` 或 `session/resume` 使用 |
| `!delete [number\|session_id]` | 无参数时对当前会话调用 ACP `session/delete`；否则删除上次 `!list` 中的会话。回复包含标题及 ID。删除其他会话时保留当前绑定并清除列表缓存：按编号删除前再次运行 `!list`。删除当前会话只在成功后清除绑定及可见上下文。 |
| `!stop` | 停止活动运行，不删除其 ACP 会话 |

`!delete` 不会物理移除 LangBot 运行审计记录。它删除 ACP 会话并开始新的 LangBot 上下文代次，因此旧会话记录条目不再纳入后续上下文。如果 ACP 删除失败，保留当前绑定以避免 LangBot 与 ACP 状态分歧。

立即执行 `!stop` 取消要求 LangBot Host 在每会话并发槽之前识别控制命令。旧 Host 将其作为普通命令排队，无法立即停止已运行的任务。

群聊中，`!new`、`!switch` 和 `!delete` 要求机器人管理员权限。`!stop` 可停止同一成员启动的运行；机器人管理员可停止群内任何活动运行。

## 引导（后续输入）

此 Runner 声明 `capabilities.steering: true`。当运行仍在进行，用户发送另一条消息时，
LangBot 将其吸收到活动运行中，而非开启新运行。
Runner 在每个轮次边界通过 `steering_pull` 排空这些后续输入，
并将其作为恢复同一会话（`session/resume` 或 `session/load`）的额外 ACP
`session/prompt` 轮次执行。
没有剩余后续输入时，运行发出单个终止 `run.completed`。

注意事项：

- 后续输入在轮次之间注入，而非 token 中途。
- 后续轮次当前仅携带文本；尚不转发后续输入中的附件（首轮仍按下文映射完整多模态输入）。
- 在 `daemon` 模式中，仍排空后续输入（不丢失消息），但跨后续轮次的会话连续性仅为尽力而为。
- 引导仅适用于具有对话作用域的运行；否则 Runner 透明回退至单轮执行。

## 多模态输入

Runner 接受 LangBot 结构化输入和附件，根据所选 Runtime 的 `agentCapabilities.promptCapabilities`
将其映射为 ACP `session/prompt` 内容块：

- 仅在 Runtime 声明支持图片提示词时，将内联图片 base64/data URL 作为 ACP `image` 块发送；
- 仅在 Runtime 声明支持嵌入上下文时，将内联文件 base64/data URL 作为嵌入 ACP `resource` 块发送；
- URL 支持的图片或文件作为 ACP `resource_link` 块发送；
- 不会静默丢弃不受支持的内联附件；提示词收到简短附件说明，解释未发送哪些内容。

服务商支持仍取决于启动的 ACP 可执行程序。不声明支持图片提示词的 Runtime 仍可处理普通文本输入和 URL 资源链接，但不会收到内联图片字节。

内置服务商命令有意不锁定版本，并假设所选 Runtime 可在目标机器运行。
内置预设必须通过 `loadSession` 或 `sessionCapabilities.resume` 支持 ACP 会话恢复；
否则此 Runner 会在每个 stdio 进程退出后静默降级为单轮执行。

| 服务商 | 默认 ACP 命令 | 已验证会话恢复信号 |
| --- | --- | --- |
| `auggie` | `npx -y @augmentcode/auggie --acp` | `loadSession` |
| `autohand` | `npx -y @autohandai/autohand-acp` | `loadSession`, `session/resume` |
| `claude-code` | `npx -y @agentclientprotocol/claude-agent-acp@0.62.0` | `loadSession`, `session/resume` |
| `codebuddy-code` | `npx -y @tencent-ai/codebuddy-code --acp` | `loadSession` |
| `codex` | `npx -y @zed-industries/codex-acp` | `loadSession`, `session/resume` |
| `deepagents` | `npx -y deepagents-acp` | `loadSession` |
| `dimcode` | `npx -y dimcode acp` | `loadSession`, `session/resume` |
| `dirac` | `npx -y dirac-cli --acp` | `loadSession` |
| `factory-droid` | `npx -y droid exec --output-format acp-daemon` | `loadSession`, `session/resume` |
| `gemini` | `npx -y @google/gemini-cli --acp` | `loadSession` |
| `glm-agent` | `npx -y glm-acp-agent` | `loadSession`, `session/resume` |
| `kilo` | `npx -y @kilocode/cli acp` | `loadSession`, `session/resume` |
| `opencode` | `opencode acp` | `loadSession`, `session/resume` |
| `pi-acp` | `npx -y pi-acp` | `loadSession` |
| `qwen-code` | `npx -y @qwen-code/qwen-code --acp --experimental-skills` | `loadSession`, `session/resume` |

以下支持 ACP 或与 ACP 相关的 CLI 不是内置预设，因为当前不符合此 Runner 的会话恢复标准：

| 服务商 | 原因 |
| --- | --- |
| `agoragentic` | `initialize` 报告 `loadSession: false`，且无 `session/resume`。 |
| `cline` | 验证期间无头 `initialize` 未完成，因而无法确认会话恢复。 |
| `cursor` | 公开报告显示声明了 `loadSession: true`，但 ACP 创建的会话执行 `session/load` 失败。 |
| `github-copilot` | 验证期间从注册表通过 npx 启动未能启动可用 ACP 二进制文件。 |
| `goose` | 上游文档表示 ACP 服务商尚不支持会话恢复或 fork。 |
| `kimi` | 公开 issue 报告 ACP 加载/切换时以空历史启动，即使 CLI 历史存在。 |
| `langcli` | 验证期间没有可通过注册表/npm 验证的 ACP stdio 包。 |
| `nova` | 验证期间无头 `initialize` 未完成，因而无法确认会话恢复。 |
| `qoder` | 公开报告显示尽管 `loadSession: true`，但 ACP 创建的会话在进程重启后无法加载。 |
| `sigit` | 测试环境中无法验证打包的二进制文件，也未发现公开会话恢复证据。 |

来自公开 ACP 注册表的其他兼容 ACP Runtime 仍可通过 `provider=custom` 和 `acp-command` 使用。
DeepSeek 官方 Deep Code CLI 尚不是内置预设，因为当前公开文档描述交互式 `deepcode` CLI 和 MCP 支持，
但未记录 ACP stdio 模式。

对于通过 SSH 的远程 Claude ACP 进程：

```text
provider = claude-code
location = remote-ssh
ssh-target = yhh@101.34.71.12
workspace = /home/yhh/langbot-e2e/acp-workspace
```

远程模式不连接长期运行的 ACP TCP 服务。LangBot 自己通过 SSH 启动 ACP 进程：

```text
LangBot host
  -> ssh user@host "cd <workspace> && exec <acp-command>"
  -> ACP JSON-RPC over ssh stdio
```

启用 LangBot 资产时，Runner 还在 LangBot Host 上启动临时运行作用域 MCP 桥接，
并在同一 SSH 连接上添加 SSH 反向隧道：

```text
remote ACP process
  -> http://127.0.0.1:<forwarded-port>/mcp
  -> SSH -R tunnel
  -> LangBot run-scoped MCP bridge
```

远端 Host 必须允许从 LangBot Host 非交互式 SSH 登录，并已安装所选 Agent Runtime、完成认证，
且可在非交互式 shell 的 `PATH` 上使用。

平台说明：

- Linux 远端：默认路径。包装器使用 `bash -lc`，创建工作区目录、切换到该目录，再 exec `acp-command`。
- macOS 远端：如果远端具有 `bash` 且所选 Agent Runtime 可用于非交互式 SSH 会话，则与 Linux 相同。
  如果缺少 Homebrew/npm 路径，通过 `env-json` 设置或使用绝对命令路径。
- Windows 远端：与 Linux/macOS 不完全相同。手动配置隐藏的 `remote-shell=powershell` 键；
  包装器使用 PowerShell 创建工作区并运行 `acp-command`。
  Windows OpenSSH 必须支持反向转发，LangBot MCP 资产才能工作。尚未暴露一等 Windows UI 选项。

如果网络策略阻止 SSH 反向转发，设置 `mcp-bridge-transport=http` 并将
`mcp-public-url` 设为远端 Host 可访问的 URL，或使用 `langbot-assets-enabled=false` 禁用 LangBot 资产注入。

## 运行作用域的 LangBot 资产

默认情况下，插件为每次运行启动临时运行作用域的 MCP 桥。
桥接 URL 与 token 注入 ACP `mcpServers`，运行结束时停止桥。

在 `location=daemon` 中，ACP 进程不直接调用插件的 MCP 桥。
用户侧 daemon 启动 localhost HTTP MCP 代理，将该本地 URL 注入 ACP，
然后通过已打开的 WebSocket 连接将 MCP JSON-RPC 请求转发回插件。
插件使用当前运行的 `RunnerAPIProxy` 处理请求，因此 LangBot 资产仍限定于
`run_id` 及 Host 授权快照。此路径不要求用户工作站具备公网 IP 或入站端口。
Runner 代码应从 `langbot_plugin.api.proxies.runner` 导入 SDK 代理。

daemon 的 MCP 桥在 `initialize.instructions` 中提供工具发现和 Box 指导。
使用 `tools/list` 查看桥接工具，使用 `langbot_list_assets` 查找获授权工具及知识库。
列出底层工具时，使用 `langbot_call_tool` 调用。
如果也列出 `langbot_get_tool_detail`，先使用它检查参数。
列出 `langbot_retrieve_knowledge` 时，使用它搜索知识库。

自 v1.17.10 起的稳定 OpenCode 版本读取 MCP 服务端指令，并在桥发送指令时接收原始用户消息。
这包括 daemon 桥、SDK Asset Gateway 和支持服务端指令的 SDK 临时桥。
要在 daemon 模式中启用此行为，同时更新 ACPAgentRunner 与 Host daemon 脚本。

要使用 ACP 测试长期 HTTP MCP 网关路径，设置：

```text
langbot-assets-enabled = true
langbot-assets-mode = gateway
langbot-assets-gateway-port = 8765
```

在 gateway 模式中，SDK 启动一个与进程生命周期相同的 HTTP MCP 网关，并为每次 LangBot 运行注册短期运行 token。
网关在 `initialize.instructions` 中提供工具发现与 Box 指导。
ACP 通过 `mcpServers` 请求头接收网关 MCP URL 与 token，因此模型可调用 LangBot 网关工具而无需看到 token。
`Authorization` 请求头含有效运行 token 时，`tools/list` 仅列出当前运行获授权的工具。
无 token 时返回完整目录用于发现。拒绝无效 token。完整目录包括：

- `langbot_list_assets`
- `langbot_get_current_event`
- `langbot_history_page`
- `langbot_retrieve_knowledge`
- `langbot_get_tool_detail`
- `langbot_call_tool`

Host 授权的平台与事件动作通过同一 MCP 界面投影为 `tool_type=platform` 工具。
使用带 `asset_types=["platform_tools"]` 的 `langbot_list_assets` 检查它们，再通过 `langbot_call_tool` 调用。
事件级动作目标由 LangBot 为当前运行冻结；平台级动作可接受显式目标 ID。
ACP 进程从不直接接收平台适配器或其凭据。

无 token 可用的目录兼容 Dify 等缓存 MCP 服务商工具的平台。
对于此类平台，同一网关可将短期 `run_token` 作为工具参数而非 HTTP 请求头接受。
注册带 `/mcp` 路径的服务商 URL，例如
`http://<langbot-host>:8765/mcp` 或 `langbot-assets-gateway-public-url` 中配置的值。

## 完整配置索引

除了上述通用字段，当前 Runner 还暴露：

- `model` 和 `thought-level`，用于选择模型与思考预算。每个新建或恢复会话均通过 Runtime 的 ACP 会话配置选项（`model` / `thought_level` 类别，回退至 `session/set_model`）应用。取值必须是 Runtime 声明的选项之一，否则运行失败并列出这些选项。思考等级取决于选定模型（例如 Claude Haiku 没有）。
- `daemon-connect-timeout`，用于等待选定 daemon。
- `langbot-assets-gateway-host`、`langbot-assets-gateway-port`、`langbot-assets-gateway-public-url` 和 `langbot-assets-token-ttl`，用于 Asset Gateway 模式。
- `ssh-connect-timeout`、`ssh-extra-options` 和 `ssh-identity-file`，用于 SSH 执行。
- `startup-timeout` 和 `initialize-timeout`，用于 ACP 进程启动与握手截止时间。
- `create-session-if-missing`，用于恢复回退行为。
- `streaming`，用于增量输出。
- `append-run-scope-prompt` 默认为 `true`，在 LangBot 资产启用时生效。当桥接省略服务端指令或尚未确认 ACP Agent 支持时（包括较旧和预发布 OpenCode 版本），它向每次 LangBot 运行的第一条用户消息添加简短工具发现与 Box 指导。Claude Code 还接收简短提示，要求在前台调用工具、等待结果，并在调用被拒绝时停止并报告。设置为 `false` 可在所有模式下发送原始用户消息。
- `mcp-servers-json`，用于额外 MCP 服务端配置。

## 范围

此插件有意不实现 Agent 平台、任务看板、工作区管理器或服务商特定 CLI 行为。
服务商配置、登录、可用模型及工具权限语义仍属于所启动的 ACP Agent 可执行程序。

## 共享 worker 候选 / daemon 升级

在专用 worker 中运行该插件。
它是候选版本，而非认证或厂商执行证明。本地、remote-SSH 和 daemon 模式仍可用。
原生子进程使用 worker 的 nsjail/cgroup 策略，而非独立 Box 托管进程配额。

- 共享原生模式默认为 **`/data/workspace`**，是安装私有可写目录。
  显式原生路径必须在 jail 内存在且可写；`/plugin` 为只读。专用/OSS 默认值不变。
- 共享 daemon 监听器要求**每个安装使用不同随机 token**（至少 32 字符、至少 12 个不同字符；使用
  `python -c 'import secrets; print(secrets.token_urlsafe(32))'` 生成）。
  长度检查不能证明随机性或跨安装唯一性：配置唯一秘密，不复用示例/配置默认值。
  回环地址在 worker 之间共享。为每个安装分配唯一显式 `daemon-port`，
  并为远程客户端配置 TLS 路由；端口冲突时失败并提供配置指导。
- 在目标上从此精确插件版本同时升级 **`daemon.py` 及其完整的 `pkg/` 目录**。
  在 daemon 环境中安装其 `requirements.txt`，并在切换插件前升级 Plugin Runtime SDK。
  两端都必须支持 SDK 的 `coding-relay-v1` 协议。
- daemon ID 无法替换已连接 socket。任务/事件/MCP/完成均属于已接受的 socket 实例。
  取消撤销运行工具，并等待客户端进程组清理后再确认，否则隔离该 daemon。
  断连后在任何重连之前取消并等待客户端任务。
- 未解决的共享任务在 `/data/.coding-relay-v1/<runner-prefix>/` 下保留 `.pending` 标记；
  worker 重启**不会**清除。运营者移除标记并重连前，停止并验证目标上的所有远程任务。
  永不通过重命名目标绕过栅栏。取消不会回滚已派发的 MCP/SSH/上游副作用。
- 远程 SSH/daemon 账号是**可信执行目标**，而非独立租户沙箱。
  终止本地 SSH 不证明远程进程树退出；使用受控目标并在复用前验证远端静止。
  POSIX 清理覆盖仍处于启动进程组内的后代；故意分离的进程需要目标所有者清理。
- 在 jail 可见位置安装已审查 CLI/SSH 二进制文件，并配置安装所有的凭据。
  这些是功能前置条件，与认证、签名及双 Workspace 真实验收分开。
  不要放宽全局 Box 策略或使用未经审查的自动安装器来满足这些条件。

使用 `location=local` 时，普通文档附件从获授权的运行引用复制至 ACP 工作目录。首个提示词列出其真实本地路径。文件过大无法放入原本的嵌入提示词时，仍可由本地脚本打开。图片和音频保留其 ACP 提示词格式。

本地文件投递默认启用。要发送结果，将结果写入提示词所示的**当前运行输出目录**，并以文件名调用 `deliver_output_file`。Runner 仅在 ACP 轮次成功后发送选定文件，并使用原始对话的回复权限。输出投递需要启用 LangBot 资产桥、兼容 Core 和 SDK，并具有回复权限。使用可信或隔离的 ACP 执行环境。设置 `local-output-files-enabled=false` 可同时禁用入站文档暂存及本地文件返回。远程 SSH 和 daemon 模式保留现有提示词输入。
