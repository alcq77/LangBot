# 编码 Runner：SDK 0.6.0b5 阻塞共享运行时发布

这是依赖设计与可复现的 **RED 门槛（未通过）**，不是实现或认证。适用于 ACPAgentRunner 0.1.12、ClaudeCodeAgent 0.1.10 和 CodexAgent 0.1.16。未移除任何受支持模式，未修改版本、依赖或声明，也不应根据此工作签署新软件包。

## 来源及实际检查的边界

- 插件基础版本：官方 `langbot-app/langbot-plugins` main `bacb88696dc9b41f65857c35c9d6bd431d4924b5`。
- SDK：已安装真实 `langbot-plugin==0.6.0b5`；验证了全部 245 条含 SHA-256 的分发 RECORD 记录。未修改 SDK/Core 源码。
- 检查的 Host：精确的公开 Core `e897c575e048941f68593f61e53f4b451668a1d5`，由父发布的 `core-merge.json` 解析（简要交接信息将短 SHA 与版本拼接）。最初查询 `e897c5754` 返回 422；未根据该不存在的修订得出任何结论。
- 新增专门测试：`Runner/certification-tests/test_coding_runner_shared_blockers.py`。使用真实 SDK 导入、真实回环 WebSocket hub/daemon 交换、真实一次性 ACP 子进程及真实 Codex 文件系统准备。不使用实际运行的 daemon、SSH 目标、厂商模型、账号或秘密。
- 历史精确归档包由 `PluginArtifactStore.install_package` 加载，并由 `PluginDependencyEnvironmentStore.prepare` 检查，不只是比较 requirements 字符串。准入前，将软件包中全部 Python 和 requirements 字节与受审查源码比较。
- 这些测试刻意在同一解释器中混合相互冲突的配置，展示可重用库/插件的不安全行为；**它们并不证明已部署的按安装隔离 worker 存在跨租户访问**。单靠进程隔离不能替代 Host 对本地路径与执行的受支持授权管理。

| 精确历史归档包 | SHA-256 | b5 准入 |
|---|---|---|
| ACPAgentRunner 0.1.12 | `39dad83666eb27e6b7e2d0f6e28a05bdcc8a53accf517eddb4748a256ba3631a` | 拒绝：锁定 b3 |
| ClaudeCodeAgent 0.1.10 | `269c2ed34436234d21a94b7faf234a76ddc40310ad78f518eeaf3873c812a15c` | 拒绝：锁定 b3 |
| CodexAgent 0.1.16 | `7aa4721b9b3104b330de23e52b89a45b382498768406c83cb33d13a9fd6469f9` | 拒绝：锁定 b3 |

## 已复现的阻塞项

1. **三个 daemon 路径均通过 A 的连接路由 B 的配置。** 使用合成令牌 A 启动真实 SDK hub，连接 daemon，然后以令牌 B、不同端口及相同 daemon 显示 ID 调用各真实 Runner 的 `_run_daemon`。已认证的 A socket 收到 B 的 `run.start` 及提示词/工作区负载。每个 Runner 在 `hub.is_running` 时跳过 `hub.start()`，绕过现有冲突检查。正向对照证明使用 B 调用 `start()` 会被拒绝。仅添加该调用可使冲突时安全拒绝，但无法提供安装所有权或可用的共享监听器。
2. **SDK 缺少 daemon 事件所有权验证。** 两条通过 hub 认证的真实 WebSocket 中，daemon B 可针对 A 的已知任务 ID 发出完成事件；A 的迭代器接受该事件。`api/agent_tools/daemon.py:389-461` 丢弃运行事件/完成事件的发送者身份，且不比较 MCP 请求发送者与任务所有者。该探测证明在已知任务 ID 时存在事件注入，并非证明可发现随机任务 ID 或在部署环境实施利用。
3. **取消操作缺少远程静止确认。** 取消任务时 hub 遗忘该任务，再尽力发送 `run.cleanup`；故意不配合的 daemon 可以不停止。不存在确认、租约墓碑或隔离状态。测试并非声称所有标准 daemon 都忽略取消；它证明 Host 不能根据本地取消结果认证远程已经完成。
4. **Codex 的唯一运行目录并不构成隔离。** `_prepare_local_codex_home` 创建不同的 A/B 目录，但将 worker 的 `CODEX_HOME/auth.json` 和相同的 `sessions` 树链接或复制至两者。测试通过 B 的运行 home 读取合成的其他主体凭据/会话文件。未检查任何真实 home。
5. **ACP 继承 worker 环境，且未经 Host 授权即可接受 local cwd。** 真实 `AcpStdioClient` 使用 `env={}` 启动一次性 Python 子进程；子进程接收合成的仅 worker 可用秘密，并在配置的临时 cwd 中运行。Claude 和 Codex 使用相同的 `env = {**os.environ, **config['env']}` 本地/SSH 启动模式（静态证据：`pkg/native_cli.py:628` 和 `:924`）。该探测未动态执行二者的完整原生启动器。
6. **所有精确旧软件包均无法通过 b5 依赖准入。** 无一进入安装器。仅修改版本/锁定依赖/声明会掩盖准入失败，并不能修复授权问题。

默认测试结果：**2 个对照通过，10 个安全/准入断言 strict-XFAIL**。强制执行模式：**2 通过、10 失败**，退出码 1。这是阻塞发布，不是 12 项测试认证 PASS。SDK Pydantic 弃用警告与失败分开统计。初始证据还保留了一处已纠正的测试工具笔误（`invoke_tool` 与真实 `call_tool`）。

## 实际 b5/Host 能力边界

`Runner.get_run_api(ctx)` 创建绑定到调用的 `RunnerAPIProxy`。公开 API 提供限定作用域的 `get_box_status`、`list_boxes`、`acquire_box`、`bind_box`、附件导入/导出及普通 `call_tool`；**没有公开的双向进程启动/stdin/stdout/等待/停止 API，也没有 daemon 注册表/租约 API**。`ctx.api` 在 `Runner.invoke` 期间存在；`ctx.get_run_api` 不是 b5 的接口。

Core 精确版本的 `pkg/plugin/box_actions.py` 通过经过认证的 action 上下文验证运行会话/调用者和 Box 能力。这是需要扩展的边界，而非 Runner 配置中的租户名称。`pkg/box/runner.py:142-158` 仅允许 `image` 选项；插件无法提供挂载、资源策略或执行身份。绑定检查 Workspace 成员资格，并防止切换已绑定的运行。

虽然存在底层 Box 托管进程原语，但它们未通过 Runner proxy 暴露。在精确发布版中，`pkg/box/service.py:559-561` 明确拒绝 Cloud 托管进程；`:522-555` 强制关闭网络，而 `pkg/box/admission.py` 强制托管进程额度为零。一次性 `exec` 工具不是 ACP/Codex 双向传输。使用隐藏的 Box 凭据、非托管后台进程、通过反复轮询文件绕过托管进程门槛，或回退到本地子进程，都会违反这些契约。网络关闭也会阻止正常服务商认证/模型访问与 ACP npx 适配器下载。

## 提交父项目批准的最小依赖变更（提案，尚未发布）

### 1. 由 Host 所有的执行目标及运行租约

在经过认证的 Host 边界新增小型执行代理。通过受支持的所有者/管理员管理 API 注册 `target_ref` 记录，绝不来自任意 Runner 配置。记录绑定后端（`box`、`ssh`、`daemon`）、Workspace/安装访问策略、凭据引用、工作区根目录、可执行程序/网络策略及代次。使用现有已认证 action 上下文与运行台账推导有效 Workspace、安装、已安装制品及活动运行；调用者不得提供具有授权效力的租户字符串。

暴露以下**新增**运行作用域 SDK 操作（名称是提案，并非 b5 API）：

| 操作 | 除隐式 `run_id` 外的新增请求字段 | 响应/契约 |
|---|---|---|
| `open_run_process` | 幂等 `request_id`、已授权 `target_ref`、argv、相对 cwd、显式环境覆盖、可选不透明恢复句柄 | 不透明进程句柄、代次和有界 I/O 限制；若调用者收到句柄前断开，应协调请求 ID |
| `write_run_process` | 句柄、序号、有界字节、EOF 标志 | 幂等接受序号，显式背压 |
| `read_run_process` | 句柄、游标、字节上限、有界等待 | 有序 stdout/stderr 字节、下一游标、退出状态；有界缓冲区且重试不丢事件 |
| `get_run_process` | 句柄或打开请求 ID | 权威生命周期状态、代次、退出状态及清理/隔离状态 |
| `close_run_process` | 句柄或打开请求 ID、原因 | 停止进程组、排空/撤销资源、确认静止；不确定时保留隔离墓碑而非报告安全停止 |

能力发现可使用现有 Host 生成的可用 API 元数据；缺失时必须在任何监听器、文件写入或子进程启动之前失败。每次操作重新验证活动运行、安装代次和句柄所有权。状态必须在代理重启/协调/卸载时保留或显式失效。进程句柄不能作为可恢复对话 ID；恢复句柄单独限定于安装、目标代次及对话。跨运行续接需要 Host 验证，而不是原始厂商会话 ID。

### 2. Box 后端与策略前置条件

基于 Box 所有的进程监督实现代理，而非插件 worker 文件系统。不要向插件暴露 Box 控制令牌/socket URL。显式将 `location=local` 映射到托管编码目标，并记录迁移方式：路径位于其获授权工作区内，而非任意 Host 绝对路径。保持专用模式行为不变；不受支持的旧共享配置应明确返回迁移错误，绝不可静默移除模式。

编码配置需要获批准、限定作用域的托管进程额度与限制服务商/注册表出站访问，或者预装锁定版本的 CLI/适配器并配合模型代理。不要静默启用 Cloud 通用网络访问或取消现有全局沙箱策略。工作区存储、HOME、XDG 缓存、CLI 凭据及会话必须在获授权目标作用域内配置。环境从白名单起步；不继承 worker `os.environ`、SSH agent、Docker socket 或共享 Codex home。验证符号链接/路径穿越，并禁止环境覆盖 CLI 凭据/缓存保留路径。通过 Host 作用域的存储和显式并发写控制保留每对话恢复能力。

### 3. SSH 与 daemon 后端

通过同一代理保留两种模式。SSH `target_ref` 解析已批准的主机名、主机密钥策略、秘密引用及远端根目录；运行配置不得任意选择主机/密钥文件或通过额外 SSH 参数绕过白名单。远端监督器采用相同的进程组停止确认/租约要求。

daemon 监听器归可信代理/运营方所有，不归插件初始化或进程全局 SDK 密钥所有。注册凭据绑定安装/目标身份；hello 提供的显示 ID 与租户字符串无授权效力。将每次连接实例及每个任务绑定至该身份。验证事件、完成、MCP 及取消确认发送者是否匹配**任务所有者 + 实例 + 代次**。全部队列/锁以可信所有者及不透明任务句柄为键。仅知道任务 ID 永远不能授权投递或工具。共享 daemon 目标禁止空令牌。

扩展 daemon 协议，加入有界队列/输出/帧大小、顺序帧、取消确认、心跳/租约过期及重连协调。返回完成前撤销 MCP/资产能力。如果 daemon 断开或无法证明停止，隔离该目标并保留未解决任务状态；不要将另一运行路由至同一可变会话。这并非仅重命名 `_global_hubs` 键。

### 4. 依赖发布后的 Runner 重构

保留协议解析、流式输出、审批提示、引导、多模态输入和对话状态行为。将本地/SSH stdio 和 daemon 启动传输替换为上述绑定调用的句柄。通过可信调用快照读取有效安装配置；不要把进程环境回退或缓存的全局配置作为授权依据。通过现有每调用 API 路由 LangBot 工具；Host 托管的 MCP/资产租约只能关闭所属运行，并避免 worker 全局监听器设置。

先发布 SDK/Host/代理契约及获批策略，再实现全部三个 Runner 传输方式。如果仅 daemon 模式可用而本地/SSH 静默消失，不得标记软件包为共享安全。以后若明确选择支持子集，那是另行批准的产品/迁移决策，不代表此次修复完成。

## 必需的 GREEN 与软件包准入门槛

1. 移除现有断言上的标记后运行，保留历史 RED 结果。增加同一 worker 中两个所有者的真实 SDK RPC 测试，涵盖重复显示/会话 ID、冲突凭据/配置、跨代次句柄及敌对 daemon 事件/MCP 注入。
2. 实际执行 Box 代理进程 I/O 与获批网络行为，而非仅 Host mock。测试本地/SSH/daemon 模式、模型会话、续接、审批、工具访问及文件导入/导出行为一致性。
3. 在启动确认前、输入/输出期间以及重复取消期间进行取消；证明进程组退出或持久隔离。覆盖 daemon 断开/替换、租约过期、突发输出上限、worker/Host 重启及卸载。断言 A 取消时 B 仍可使用，且没有意外共享令牌/会话/工作区。
4. 仅在依赖及行为通过后，升级届时的版本，锁定真实已发布 SDK，添加共享声明，并从已提交快照在仓库外构建官方 `lbp` 归档。仅凭 b5 不适合生成新归档。
5. 验证精确归档依赖准备与缓存回读，不能安装影子 SDK；验证打包后的发现/RPC、独立精确摘要审查、正常签名及限定作用域的双 Workspace 验收。现有未签名 b3 归档仍被拒绝；不得强制安装或仅依据清单进行认证。

## 本地复现

使用带 pytest/pytest-asyncio 的只读 b5 解释器，与旧版 SDK-stub 套件分开：

```bash
export CODING_RUNNER_RELEASE_DIR=/path/to/retained/runner-release/packages
# Known-blocker inventory, not approval:
$B5_PYTHON -m pytest Runner/certification-tests/test_coding_runner_shared_blockers.py -q
# Actual RED release gate (expected exit 1 until dependencies/implementations exist):
CODING_RUNNER_ENFORCE_SHARED_SAFETY=1 $B5_PYTHON -m pytest \
  Runner/certification-tests/test_coding_runner_shared_blockers.py -q
```

如果未提供归档，三项精确归档测试会显式跳过；该运行无法证明软件包准入。本地运行证据包括 JUnit/日志、SDK RECORD 验证、精确公开 Host 源码与 `/home/rock/work/coding-runners-shared-evidence/` 下的归档哈希。未进行发布、批准、签名、真实账号使用、SDK/Core 编辑或聚合 CI/锁文件变更。
