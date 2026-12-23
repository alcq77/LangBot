# Box 网络文件传输

Issue #3010 增加文件传输与显式 Core 附件网络模式。SDK 客户端通过 WebSocket 或 stdio 使用现有已认证操作 RPC 连接。
Core 与 Runtime 无须共享目录即可进行这些调用。

## 客户端契约

`ActionRPCBoxClient.upload_file(session_id, path, content, action_context)`
接受字节并返回 `path`、字节 `size` 与 SHA-256 回执。
`download_file(session_id, path, action_context)` 检查回执后返回字节。
两者均要求现有会话及显式可信 Workspace 上下文。

路径必须为会话 Workspace 挂载之下的规范化绝对 POSIX 文件路径。
拒绝额外挂载、该 Workspace 外的路径、链接及非普通文件。
拒绝向只读 Workspace 上传。此初始契约不读取 Workspace 外部的容器本地文件。

Runtime 对每文件强制 `box.limits.max_rpc_file_bytes`（默认 20 MiB）。
一次调用传输一个文件。Core 的运行绑定调用方仍负责附件数量、聚合字节预算及运行授权。
ActionContext 绑定实例、Workspace 及部署代次；不携带运行 ID。

## 传输与完成

文件使用现有 16 KiB FILE_CHUNK 协议。发送前即知高熵传输键，使取消能在相同连接上移除部分暂存数据。
已完成上传由 `box_upload_file` 消费；下载使用 `box_download_file`。
`box_delete_file_transfer` 仅移除所提供上下文拥有的暂存数据，包括部分上传。
清理接受旧代次且不推进代次隔离，因此交接不会使其暂存数据搁置。

Workspace 范围的 FILE_CHUNK 请求保留其上下文，并通过准入与代次检查。
无上下文的旧版传输仍受支持，但无法被新的 Workspace 范围上传操作消费。

接收方将部分载荷保持私有。上传验证大小及 SHA-256，再通过原子替换发布完整 Workspace 文件。
使用相同路径及字节重试是安全的。发布后超时或取消可能留下完整新文件，因此调用方必须将中断的确认视为未知结果，可以重试。下载不删除源文件。

每个块使用现有 15 秒 RPC 超时。上传发布及完整下载 RPC 具有 60 秒超时。
取消请求对端清理；本地文件系统提交在释放会话锁之前完成。
文件 I/O 与会话执行及删除串行化，并持有防止空闲过期的租约。
临时传输载荷在完成/取消或连接关闭时删除。清理失败通过操作或客户端日志报告。

传输采用分块，但这些有界 SDK 方法在内存中组装一个文件，并非无界流式 API。

## 后端与推出

Docker/Podman 以及 nsjail 使用 Runtime 自己的 Workspace 映射。
当 Runtime 用户无法访问某个 Docker/Podman Workspace 文件时，由现有容器默认用户运行有界文件辅助程序。
上传字节使用 stdin，下载使用具有独立大小上限的二进制 stdout。
辅助程序在发布前验证上传长度及摘要，并在取消释放会话锁前完成清理。
显式不安全 host 后端使用其受管理 Workspace。
这些本地后端需要描述符相对路径的不跟随链接文件系统操作及 Runtime 可见的 Workspace。
E2B 使用其原生文件 API 传输字节，并使用私有暂存及受限远程命令安全发布 Workspace 文件及下载快照。

Core 附件及导出操作始终使用这些操作。
使用这些方法的调用方需要包含 Box 文件传输操作的 Runtime SDK；旧 Runtime 报告不支持操作或 INIT 握手失败。

## 可选加入的真实验证

运行 `sdk/tests/e2e/test_box_file_transfer_live.py`，每次使用
`LANGBOT_FILE_TRANSFER_BACKEND=docker`、`nsjail` 或 `e2b` 中一种。
每次调用创建一个沙箱，每文件最多传输 64 KiB，运行五秒校验和/复制命令，并验证取消及大小拒绝。
E2B 创建限制于 120 秒生命周期。Docker 要求现有 `python:3.12-alpine` 镜像。
nsjail 要求获授权执行环境，且其映射 UID 可遍历祖先目录。

对于自托管 E2B，提供现有 `E2B_API_URL`、`E2B_SANDBOX_URL`、
`E2B_API_KEY` 及可选 `E2B_TEMPLATE`。
冒烟测试使用默认 Docker 的 Runtime，配置一个显式 E2B 会话，并在构建该会话连接配置后清除全局 E2B 变量。
文件传输必须保留该会话的后端、自定义端点及重连路由头部。

Docker、nsjail 及自托管 E2B 的 Linux 验收均通过。
清理检查查询确切的 Docker 容器、nsjail 会话目录或 E2B 沙箱，覆盖运行及暂停两种状态。
E2B 查询必须先找到创建的沙箱，再确认删除后不存在。
这避免误将不支持的详情端点 404 视为清理成功。

## Core 仅网络模式

网络 RPC 为 Core↔Box 唯一文件契约。
启动要求兼容 SDK 及 Runtime，并直接报告传输失败。Core 绝不读取、写入或清理 Box 主机目录，已弃用的
`file_transfer_mode` / `workspace_mode` / `local_mounts` / `local.host_root` 键均记录警告并忽略。

入站文件使用 Workspace 范围的上传调用。
每个输入引用保留自身目录。
失败或取消的批次仅在文件内容仍匹配提交字节时移除尝试传输的文件。

针对显式选取的输出，小型沙箱命令准备不可变 Workspace 快照，并仅返回有界元数据。
然后文件字节使用下载 RPC。
如此支持 Workspace 外的源文件，而不授予 Runtime 主机任意路径访问权。
有界日志使清理可在准备工作终止后恢复快照。
元数据将每个快照绑定到其请求位置，因此后端路径重写不会改变文件标识。

Core 在注册输出句柄前验证完整批次。
已验收文件使用现有摘要检查的清理确认；清理警告仍保持已验收句柄有效。

临时快照消耗 Workspace 磁盘空间。
Cloud 启动仍执行其共享 Workspace 就绪挑战，其迁移在第五阶段跟踪。

OSS 网络模式中，E2B 规格禁用可写主 Workspace 宿主镜像，因此后续命令无法复活已验收输出或导出快照。
只读制品挂载及旧版模式保持原行为。
输出快照准备要求可写 Workspace；只读 Workspace 的网络导出在任何传输前失败，要求可写配置档或旧版模式。
命令超时/取消仍使沙箱退役；容器本地未提交文件无法在该退役后保持持久。

## 持久 Workspace

带 `durable_workspace` 的会话使用归属某 Workspace 及名称的目录。
该目录不会随会话移除，也不会在 Runtime 关闭或空闲回收时删除；
`box_delete_durable_workspace` 移除它，`box_get_durable_workspace` 报告其大小。
它们需要无准入的网络 Workspace，Runtime 状态中将其公布为 `durable_workspace` 功能。
Workspace 超过自身配额后，在两倍配额前仍可用于整理。唯一使用方见 `box/assistant.py`。
