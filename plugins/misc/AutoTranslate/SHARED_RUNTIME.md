# 共享运行时源码候选版本（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 和 `componentModel: stateless-v1`。
已依据多租户约定进行源码审查，但**并未认证**，也不声称已通过真实租户验收。

- 每次事件均使用 `plugin.get_config()` 读取配置（`target_language`、`model`、
  `min_text_length`、`enable_private`）。租户配置不会复制到插件、`Translator` 组件或模块全局变量。
- `initialize()` 仅记录日志；共享工作进程不会使用其他安装的设置初始化，也不修改 SDK 进程全局设置。

## 每次事件

- `Translator._handle_message` 为当前事件确定启用/禁用标志、最短文本长度、目标语言及模型。
  未配置模型时，使用此次调用中 `plugin.get_llm_models()` 返回的第一个模型。
- 翻译调用 `plugin.translate(...)` 在任务局部调用上下文中使用 `invoke_llm`，
  因此 Host 模型的访问权限来自当前安装。
- 监听器通过事件专属的 `EventContext` 回复，事件之间不保留任何状态。

## 身份

不派生上游或租户身份；插件不保留用户专属状态，也不调用依赖身份作用域的 Host API。

## 测试

`tests/test_shared_runtime.py` 使用真实 SDK 的 `bind_invocation(...)` 和
`InstallationBinding`，让同一个插件/组件对象图先后跨两个不同的 `InstallationBinding` 值运行，
并断言：（a）目标语言、模型及私聊启用条件按事件解析；（b）模型回退遵循当前调用。
LLM 调用采用模拟方式，未使用真实网络或服务商账户。

## 已知限制

- 插件未提供 `requirements.txt`，测试套件只依赖 SDK、标准库和 pytest。
- 翻译质量及语言检测完全取决于 Host 提供的模型。
- 不声称已通过认证，仍需独立审查及两个工作区的调用验收。
