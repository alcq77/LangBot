# Runner 组件与流水线插件兼容性

## 产品边界

| 产品 | 实现 | 事件入口 |
| --- | --- | --- |
| 流水线 | 流水线阶段及支持 Agent 的 Runner | 接收消息 |
| Agent | 具有 `spec.usages: [agent]` 的 Runner | 已配置的事件 |
| 插件处理器 | 具有 `spec.usages: [event]` 的 Runner | `spec.events` 中声明的事件 |

Runner 是这些执行方式的唯一组件。`spec.usages` 可同时包含 `agent` 与 `event`；它们是供选择时过滤的能力，并非互斥执行模式。
已安装组件是可复用代码。用户创建处理器实例，选择 Runner 并配置，再将机器人事件绑定到该实例。
仅安装组件绝不会订阅入站事件。

## 旧版 EventListener 契约

EventListener 仍为流水线扩展。已有插件保留导入路径、处理器注册语法、事件类、基于 Query 的 API 及流水线插件选择行为。不将已安装监听器转换为独立处理器实例。

兼容性必须覆盖执行行为，不能只保证成功反序列化：

| 钩子 | 必需行为 |
| --- | --- |
| PersonMessageReceived / GroupMessageReceived | 后续阶段前读取返回的 EventContext；保留消息编辑及阻止默认处理 |
| PromptPreProcessing | 保留时机，应用返回的 default_prompt 和 prompt |
| PersonNormalMessageReceived / GroupNormalMessageReceived | 保留 user_message_alter、阻止默认处理及替代回复 |
| PersonCommandSent / GroupCommandSent | 保留命令阶段时机、阻止默认处理及替代回复 |
| NormalMessageResponded | 保留响应阶段时机、阻止默认处理及替代消息链，包括流式行为 |
| 所有钩子 | 保留插件顺序、跨安装 prevent_postorder、绑定插件过滤、Query 标识及 Workspace 范围 |

RPC 响应是新的 Python 对象。Host 代码必须消费返回值，而不能假设变更借由对象标识传播到原始 Query。
仅 Host 使用的引用（包括活跃 Query 及原始适配器消息）必须对旧版回复 API 保持可用，但不可暴露到序列化插件事件。

在 EBA 转换为旧版事件时保留源事件字段，包括群成员权限、机器人群权限及成员头衔。
缺失平台信息须与转换时丢失的字段区分。

直接执行 Agent 和事件处理器时，不能合成流水线生命周期钩子。那些钩子描述实际流水线阶段。

## SDK 与运行时

`lbp comp Runner` 生成 `components/runner`。所有组件以 `plugin:author/plugin/name` 为标识。名称在同一插件内唯一。
组件可以重写 `async run(ctx)` 并 yield RunnerResult 对象，或在 `initialize()` 中通过 `@self.handler(EventClass)` 注册有类型的平台回调。
默认 run 分发精确匹配的处理器，并回退到 EBAEvent。自定义 run 可使用 `await super().run(ctx)` 委托该分发。

两种方式共享 RunnerContext、调用绑定的 ctx.api、日志、回复、截止时间、取消、worker 隔离和运行台账。
ctx.event 为信封；ctx.platform_event 为有类型的平台载荷。
每次调用拥有自身上下文；绝不将当前上下文或运行 ID 放在共享组件或插件实例上。

除非 Runner 已发出终态结果，否则运行时在正常返回时发出完成结果。
异常使运行失败并保留此前结果。取消结果流会取消执行。不存在隐式重试或隐藏模型循环。
返回的文本及日志不发送平台消息：回复是显式的 ctx.reply / ctx.reply_stream 操作。流水线保留配置的输出阶段。

`self.plugin` 继续提供普通插件 API。ctx.api 携带运行范围资源授权，并记录工具操作。
Workspace 及安装授权仍由 Host 强制执行。运行标识与 API 操作范围是独立概念。

## 选择与可观测性

两类产品选择器发现同一 Runner 目录并按用途过滤。执行前再次验证用途。
支持事件的 Runner 必须声明事件；用户可以路由其子集，但不能扩大 manifest 声明的能力。
未配置实例不暴露任何事件订阅。路由、执行、取消及运行读取均检查 Workspace 所有权、插件范围及实例标识。

插件处理器详情页左侧为事件调试，右侧为配置及日志。
组件设置使用现有模式表单。日志及操作结果与真实平台交付区分；调试交付为 Mock。
Agent 原生交互留在 Agent 产品路径上；类型化处理器消费平台事件。
旧版流水线生命周期钩子仍在流水线路径上。

## 验证

SDK 测试覆盖两种执行方式、事件矩阵、并发上下文、终止、取消及权限。
打包的 CLI 测试生成、构建并执行发布的组件。Core 测试覆盖按用途过滤发现、事件路由、Workspace 授权及真实插件运行时传输。
RunnerDemo 提供多步操作、配置隔离及受控失败。
