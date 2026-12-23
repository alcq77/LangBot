# 共享运行时源码候选版本（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 和 `componentModel: stateless-v1`。
已依据多租户约定进行源码审查，但**并未认证**，也不声称已通过真实租户验收。

- 每次调用通过 `self.get_config()` 读取配置。AgenticRAG 不声明配置项（`spec.config: []`）；
  安装的任何数据都不会复制到插件、组件或模块全局变量。
- `initialize()` 为空，因此共享工作进程不会使用其他安装的设置初始化。
  不修改 SDK 进程全局设置。

## 每次调用

- `QueryKnowledge.call` 为每次工具调用新建 `QueryBasedAPIProxy(query_id=<call argument>,
  plugin_runtime_handler=self.plugin.plugin_runtime_handler)`，
  （`components/tools/query_knowledge.py`）；
  共享工具对象不保存缓存，因此并发调用无法观察到彼此的查询 ID。
- `DisableNaiveRAG` 读取事件专属 Host 信号 `_host_query_knowledge_available`。
  只有该信号明确为 `True` 且已选择知识库时，才设置
  `_skip_automatic_knowledge_retrieval` 并添加系统提示词。
  监听器保留 `_knowledge_base_uuids`，以便显式工具调用。
  没有该信号的旧版 Host 会继续启用自动检索。
- 检索权限来自任务局部 SDK 调用上下文；工具向代理传递运行时处理器，而非保留 API 客户端。

## 身份

不派生上游或租户身份：知识库访问范围由 Host 的基于查询的 API 决定，
而非插件计算的身份。

## 测试

`tests/test_shared_runtime.py` 使用真实 SDK 的 `bind_invocation(...)` 和
`InstallationBinding`，让同一插件/组件对象图跨两个不同的 `InstallationBinding` 值运行，
并断言：（a）每次调用都创建新的代理，携带该次调用的查询 ID 和共享运行时处理器；
（b）监听器关于朴素 RAG 的决定依据本次调用的工具可用情况，且仅修改该事件上下文。
测试模拟知识库回复和 Host 信号。

## 已知限制

- `spec.config` 为空：插件不暴露安装设置。
- Core 决定当前模型和流水线可用的工具。
- 不声称已通过认证，仍需独立审查及两个工作区的调用验收。
