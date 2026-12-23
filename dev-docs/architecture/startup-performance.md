# 启动性能（Cloud 重启）

LANG-901 于 2026-12-06 测量了 Cloud 发布：用户可见停机约 15 分钟，
其中 Core 从容器启动到就绪耗时 13 分 50 秒。本文记录目前每次启动报告的内容及重启时间优化背后的不变量。

## 阶段计时

`core/startup_timing.py` 记录每个启动阶段及每个 `BuildAppStage` 步骤：

- 每步记录 `Startup phase <name> took <s> (t+<since make_app>)`。
- HTTP 和机器人启动时记录 `Startup milestone application_tasks_started`。
- 首次插件运行时连接（包括共享状态协调）完成时记录 `Startup milestone plugin_runtime_ready`。
  就绪状态（带 `plugin_runtime_connected` 的 `/healthz`）同时切换。

在 `SetupLoggerStage` 前记录的阶段先缓冲，日志记录器可用后再写出。

共享状态协调日志将 `core_load_seconds`（Core 读取每个工作区）与 `runtime_apply_seconds`
（Runtime 应用期望状态）分别记录。Runtime 自身也记录概要行
`Plugin installation reconcile applied ...`，其中包含依赖缓存命中情况和实际安装数。

重启缓慢时，先查看这些日志，而不是猜测。

## 不变量

- **依赖环境。** 其键不含 Runtime SDK 版本。带就绪标记的已封存环境不进入生命周期限流器就直接返回，
  因此重新连接时的重放绝不会排在实际安装之后。每次准备环境时仍会验证 SDK 版本要求。
- **Runtime 状态协调。** 采用滑动窗口应用安装；缓慢的单个依赖构建不再阻塞整个批次，
  实际安装和启动仍受 `plugin.worker.max_concurrent_restarts` 限制。
- **Core 状态协调。** 每个工作区在一个租户事务中完成验证和读取，采用较小的固定并发数。
  保留结果顺序。
- **模型目录标记。** 启动模型目录扫描信任 `workspace_metadata` 中按工作区记录的
  `cloud_model_catalog.applied` 标记，该标记与目录记录在同一事务内写入。
  启动时仅重写目录或计费发生变更的工作区；每小时的完整扫描仍协调所有工作区并修复偏差。
  修改 `_sync_workspace` 或 `_model_values` 的写入内容时，应增加 `_APPLIED_CATALOG_MARKER_VERSION` 的版本号。

## 实测每工作区成本

在启用 RLS、含 4200 个工作区的本地 PostgreSQL 上，一个租户工作单元的成本为 2–3 毫秒。
绝大部分成本来自 Python CPU，因此并发只带来 1.2–1.5 倍提升。
启动性能改善因此应来自减少每个工作区的扫描遍数及其工作量，而非增加并行度。
