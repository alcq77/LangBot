# 显式导出 Box 文件

Runner 使用 `ctx.export_box_files(paths)`，传入其绑定沙箱内规范化绝对路径的非空列表。运行的 outbox 为建议存放交付文件的位置。
仅写入文件不会完成交付；LocalAgent 暴露 `export_box_files` 模型工具，不进行最终目录扫描。

Core 在注册任何新句柄前验证每个选中文件。路径缺失、不可读、非普通文件或符号链接、超过配额及畸形运行时响应均使整个批次失败，并保留文件。
选中文件读取器在现有 Box 内运行，使用其原配置及 Workspace/代次隔离。打开目录及文件时不跟随符号链接，并使用非阻塞打开方式避免 FIFO 挂起。

现有限制保持：每次调用 20 个文件及 50 MiB，每文件 10 MiB，每次运行累计 100 个文件 / 50 MiB。
原始 SDK stdout 每流限 1 MiB，包括 base64/JSON 开销，因此即便低于标称文件配额，传输也可能拒绝该批次。
只有明确的 SDK 截断提示才归类为截断；普通无效 JSON 不被猜测为大小失败。
配额错误包含阈值、已知实际值或下界、沙箱路径、保留状态及建议操作。

成功验收返回不透明的运行范围句柄，并仅删除内容仍与已验收字节匹配的选中文件。未选文件保留。
清理失败作为已验收句柄的警告，不得导致重复注册或交付。
重新读取未改变的保留文件复用其 ID；内容变化或不同源路径产生不同句柄。
已提交 ID 绝不再次返回用于另一轮交付。

`message.completed.file_ids` 将已验收文件附加到流水线自动输出。
Agent 显式回复使用 `ctx.reply_files()`。Core 验收后平台发送失败时，终止 LocalAgent，而不是重新生成或重发可能已交付的文件。
模型导出重试使用原工具/上下文/截止时间预算内的普通配对工具调用消息。不存在独立的两次尝试完成恢复循环。
已经发送的流式文本无法撤回。保留仅持续到现有 Box/运行的生命周期结束，过期与启动清理仍然生效。

## 协调依赖

该 API 需要匹配的 Core、LocalAgent 及 SDK 实现。当前 Core 及 LocalAgent 的 uv 锁文件固定至 SDK PR #180 的 SDK 提交
`b300830b0e5339e7989be237efa811bedf761d55`。
已发布 SDK 0.7.4 与 0.7.13 不包含 paths 参数。LocalAgent 在准备文件工具前拒绝较旧的 Runtime SDK。
维护者必须在发布部署前协调 SDK 发布及 Runtime 升级。

内部目录收集辅助函数保持严格有界读取及主机权限兜底；它们不定义显式 Runner 导出 API。

## 回归检查

```bash
uv run --no-sync pytest tests/unit_tests/box -q
uv run --no-sync pytest tests/integration/box/test_outbox_export.py -v -s
LANGBOT_LEGACY_PLUGIN_ROOT=/path/to/pinned/plugins uv run --no-sync pytest --required-suite local_agent -q
```

Docker 集成记录 uid/gid/mode，在 Linux 上使用非 root Core 检查 root 所有的 0600 输出的确切字节，验证 Box 复用，并拒绝跨运行句柄复用。
必需 LocalAgent 测试集使用 `tests/fixtures/legacy_plugin_identity_sources.json` 中经过完整性检查的插件源码；Core、Runtime、SQLite 与 Docker 均为真实，而模型及故障由脚本控制。
用例覆盖选择、修复、流式、工具预算耗尽、清理重试、无效响应、超时、真实台账取消及无隐式导出。

可选的 `test_live_explicit_export.py` 还需要专用 `BOX_LIVE_API_KEY` 与 `BOX_LIVE_MODEL` 配置。缺失时为跳过，而非已完成真实模型验收的证据。

## ACP 中继与回复标识

ACP 中继在空 Context 中创建其 WebSocket 监听器，并在每个作业注册工具接口时捕获 `copy_context()`。
MCP 请求仅在套接字所有权检查及作业查询成功后进入该作业上下文，并被并发分发，使慢速工具调用不会阻塞同一守护进程套接字上的 ping 或其他作业。
现有工具撤销及 SDK 调用检查仍保持；无需绕过 Core 审计。发送至 ACP 的 MCP 描述符对 HTTP `headers` 及 stdio `env` 始终使用 `[{name, value}]` 数组，包括为空时。

守护进程在 MCP `initialize.instructions` 中返回静态发现及 Box 交付指引。
`tools/list` 为当前作业解析可用工具，每次调用均在所属运行上下文中授权。

Runner 或主机守护进程在省略用户消息兜底前，检查 ACP Agent 的 `initialize` 响应中的 `agentInfo`。
在确认桥接支持服务端指令时，稳定版 OpenCode v1.17.10 及更高版本接收原始用户消息。
启用 `append-run-scope-prompt` 后，当桥接省略服务端指令或支持尚未确认时，LangBot 运行的首条提示词包含简短发现及 Box 指引。
远程 SSH stdio 桥保留该兜底，因为它们在远程主机加载 SDK。
必须同时更新宿主守护进程脚本与 ACPAgentRunner 插件，守护进程才会应用此检查。

流水线交付优先使用原始入站事件的 Source ID，而非改写后的工作消息链；必要时回退到工作 Source，并将缺失来源哨兵值归一化为 `None`。
因此导出文件回复保持绑定于适配器缓存的平台回调。
