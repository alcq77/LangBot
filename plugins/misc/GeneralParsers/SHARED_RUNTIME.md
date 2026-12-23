# 共享运行时源码候选版本（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 和 `componentModel: stateless-v1`。
已依据多租户约定进行源码审查，但**并未认证**，也不声称已通过真实租户验收。

- 每次调用通过 `self.get_config()` 读取配置（`enable_vision`、`vision_llm_model_uuid`）。
  不将租户配置复制到插件、Parser 组件或模块全局变量，因此共享工作进程不会使用其他安装的设置初始化。
- 每次调用通过 `self.get_installation_binding()` 解析安装绑定，并仅用其派生缓存键；
  调用结束后不保留绑定对象。

## 按绑定标识保存的状态

- 解析器遥测（文件名、MIME 类型、扩展名、耗时、解析错误）属于租户数据。
  它不再是进程全局单例：`TelemetryRegistry` 为每个完整安装作用域
  `(instance_uuid, workspace_uuid, installation_uuid)` 保存一份 `ParserTelemetry`。
- 有意排除作用域中的 `runtime_revision`，确保工作进程升级后仍使用同一个数据桶。
- `GeneralParsersPlugin.on_installation_revoked(binding)` 调用 `release_telemetry(binding)`，
  在卸载、禁用、工作区移除或升级时移除该安装的存储。

## PDF 执行边界

- PyMuPDF 不是线程安全的，表格查找器保留模块级页面状态
  （`pymupdf.table` 中的 `EDGES` / `CHARS`，支持的 1.x 版本系列均如此）。
  若在共享工作进程线程池中解析，并发安装可能重入这些全局变量，
  返回其他安装的页面文字或导致共享进程崩溃。
- 因此每次 PDF 解析都在专属的短生命周期解释器进程中执行
  （`components/general_parsers/isolated_process.py` + `process_worker.py`），该进程负责完整生命周期：
  打开文档 → 字体/页眉/页脚处理 → `find_tables()` → 表格提取 → 文本/图片提取 → 关闭文档。
- 仅当该进程已退出后才释放边界。硬超时（`DEFAULT_TIMEOUT_SECONDS`，300 秒）、取消或崩溃
  会在调用方恢复执行前终止并回收工作进程，因此依赖项的工作不会持续至后续请求。
  PyMuPDF 模块状态仅存在于每次解析的独立进程内，共享进程从不导入它。
- 支持的依赖范围为 `PyMuPDF>=1.24.0,<2.0.0`（见 `requirements.txt`）。
  进程边界使共享运行时在整个范围内安全，该范围限定为已验证实现的 1.x 版本系列。

## 页面作用域

`PageRequest` 不携带绑定。`ParserObservabilityPage` 从任务局部 SDK 绑定
（`self.get_installation_binding()`）解析当前安装，Host 根据页面请求的安装上下文设置该绑定。
因此 `/snapshot` 和 `/clear` 只操作调用方安装的存储，不暴露其他安装的文件名或错误。
没有活跃绑定时（直接的非调用方式或单元测试），使用独立的“无作用域”存储；
该存储永远不会接收绑定调用中的记录。

## 已知限制

- 遥测存于内存，每个工作进程独立。不跨工作进程聚合，工作进程重启后丢失。
- 无作用域存储从不合并到租户视图中，仅供直接使用。
- 不声称已通过认证，仍需独立审查及两个工作区的调用验收。
