# Runner 可用性验证

权限确认请求返回后，已启用插件仍可能处于初始化阶段。初始化完成之前，SDK 不会在 Runner 发现结果中列出该插件。
此前 Core 连续执行两次即时发现并抛出 `RunnerNotFoundError`，导致此时间窗口内的消息丢失。

## 现有修复覆盖范围

基线为 Core master `9a65a9c5b`（版本 4.11.5），SDK 版本为 0.7.23。自 v4.11.5 标签至此基线，Runner 注册表及错误类未发生改变。SDK main 仍在 `RunnerRuntimeService.list_runners` 中排除未就绪插件。

| 场景 | 现有行为及待完成工作 |
| --- | --- |
| 运行时传输重连 | Core #2968 等待传输恢复。传输可用不意味着已安装插件已完成初始化。 |
| 迁移安装 Runner | #2934 在应用迁移配置前等待，但不会保护此后的每条消息。 |
| 成员确认插件权限 | #2961 修复权限确认时安装任务停滞的问题。激活仍异步启动插件。 |
| 启动时市场扫描饱和 | #2918 重试扫描。制品缺失、下载失败及依赖失败仍需诊断或重试。 |
| 已安装插件启动或重启 | 注册表未命中时，现在最多等待已启用安装 30 秒，然后重新发现。 |
| 插件缺失、禁用或等待权限确认 | 直接失败，不等待初始化，也不改变安装状态。诊断信息区分这些原因。 |
| 插件已初始化但缺少选定组件 | 报告插件版本及流水线选择的恢复步骤。 |

等待操作使用现有 Workspace 范围内的安装查询和就绪轮询。请求取消会向下传播。调用仍强制检查启用状态和权限。消息执行开始后不会重试。面向用户的本地化提示指向插件、安装任务及运行时日志；监控和遥测执行链保留详细异常。

## Docker 复现

环境：Linux amd64、Docker 20.10.24、`python:3.12-slim-bookworm`、Python 3.12.15、SDK 0.7.23。Core 与独立 WebSocket Plugin Runtime 在测试容器中运行，使用隔离的数据目录及动态分配端口。`SPACE__DISABLE_TELEMETRY=true` 防止向 Space 发送测试数据。无需模型服务商或付费 API。

容器内执行命令：

```sh
.venv/bin/python -m pytest tests/e2e/test_runner_availability.py -q -s -m e2e --no-cov
```

真实插件测试数据将 `initialize()` 延迟五秒。测试安装该插件包并确认权限，随后立即通过 `POST /api/v1/pipelines/{id}/run` 发送消息。另一项测试将流水线指向未安装的 `langbot-team/LocalAgent/default`。

| 场景 | 基线 | 修复后 |
| --- | --- | --- |
| 权限确认后立即发送消息 | `failed`、`Agent runner not found: plugin:e2e/agent-runner-qa/default` | `completed`、`e2e echo: initialization window` |
| 缺失 LocalAgent | 回复中仅有 Runner ID | 提供可执行的插件/日志指引；监控错误含 `not installed in this Workspace` |

基线的两条断言均失败（27.79 秒）。修复后两项测试均通过（37.30 秒），包括持久化监控诊断断言。

## 回归检查

Runner 注册表、聊天处理器、连接器协调/就绪、后端国际化和流水线遥测共 91 项测试通过。
覆盖缺失/禁用/待确认的安装、最终完成初始化、停滞的 RPC 截止时间、取消、组件不可用，以及在执行链 `error` 字段中保留详细错误。完整的 `ruff check src/langbot/ tests/ tools/` 和 `ruff format src tools --check` 通过。

## 限制

Docker 复现使用确定性的 Runner 测试数据来验证真实异步插件初始化；并未据此认定各条生产遥测样本由此原因导致。
网络中断、损坏的依赖、未确认的权限及缺失的插件包不会被自动修复。
初始化超过限定等待时间仍会失败，并提供恢复指引。本变更不涉及 Windows 专属结论、SDK 发布、插件发布或 Core 发布。
