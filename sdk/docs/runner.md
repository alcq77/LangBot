# Runner

Runner 实现 Agent、插件处理器或两者的处理逻辑。
它是不同于 EventListener 的一种组件类型。旧版 EventListener 插件继续参与流水线生命周期钩子，不会自动订阅平台事件。

## 脚手架与激活

在插件项目中执行 `lbp comp Runner`。构建并安装插件，然后在 LangBot 的处理器区域创建**插件处理器**，选择组件，配置参数，再将机器人事件绑定到该实例。仅安装插件并创建实例不会激活事件订阅。

插件 manifest 声明组件目录：

```yaml
spec:
  components:
    Runner:
      fromDirs:
        - path: components/runner/
```

组件 manifest 采用如下结构：

```yaml
apiVersion: langbot/v1
kind: Runner
metadata:
  name: welcome
  label:
    en_US: Welcome members
    zh_Hans: Welcome members
spec:
  usages: [event]
  events: [group.member_joined]
  config: []
  capabilities:
    tool_calling: true
  permissions:
    tools: [detail, call]
execution:
  python:
    path: welcome.py
    attr: WelcomeProcessor
```

```python
from langbot_plugin.api.definition.components.runner import (
    Runner,
    RunnerContext,
)
from langbot_plugin.api.entities.builtin.platform.events import MemberJoinedEvent


class WelcomeProcessor(Runner):
    async def initialize(self):
        @self.handler(MemberJoinedEvent)
        async def welcome(ctx: RunnerContext):
            await ctx.log(f"Welcoming {ctx.platform_event.member.id}")
            await ctx.reply(f"Hello, {ctx.platform_event.member.nickname}")
```

## 调用契约

- `ctx.platform_event` 为有类型的 EBA 事件，包括全部公开字段。支持所有内置事件类型，包括 `PlatformSpecificEvent`。原始平台对象及 Host 的旧版事件备份不参与传输。
- `ctx.config` 包含选定处理器实例的参数。它与插件安装配置分离。
- `ctx.run_id` 标识此次调用。上下文操作使用 `ctx`；平台及 LangBot 操作和其他组件一样使用 `self.plugin`。当前调用及其授权会自动附加。
- `await ctx.log(text, level='info')` 记录一条日志。级别为 `debug`、`info`、`warning` 和 `error`；单条日志限制为 65,536 字符。日志绝不会发送平台消息。
- `await ctx.reply(text)` 调用 Host 的 `event_reply` 工具。平台能力及资源授权仍然适用，不支持的操作会显式失败。
- 正常返回即完成运行。异常使其失败并保留此前日志。关闭或取消运行会取消其处理器。不存在隐式模型循环或对副作用的自动重试。
- 注册 `EBAEvent` 作为全类型兜底。精确类型处理器优先。同一类型的多个处理器按注册顺序执行。并发运行拥有各自的上下文；不要将调用状态存放在 `self` 上。

所有组件使用引用 `plugin:author/plugin/name`。组件名称在插件内必须唯一。`spec.usages` 接受 `agent`、`event` 或两者；事件用途需要显式声明 `spec.events`。Host 按用途筛选选择项，并在调用时再次检查同一声明。

对于执行引擎，可重写 `run(ctx)`，或使用上面展示的默认类型处理器分发。两者均接收 RunnerContext。自定义 run 可调用 `await super().run(ctx)` 分发已注册处理器。
它可 yield RunnerResult 对象；执行返回且无终态结果时，运行时提供完成结果。`ctx.event` 仍为事件信封，`ctx.platform_event` 暴露有类型的平台字段。

`await ctx.get_available_tools()` 返回带有 `name`、`description`、`parameters`（JSON Schema）、`type` 及 `operations` 的可调用工具。仅含本次调用已授权的工具。
修改返回副本并不会授予访问权限。上下文操作使用 `ctx.call_tool(name, parameters)`，或在组件代码中使用 `self.plugin.call_tool(name, parameters)`。
模型、存储、知识库和平台 API 与其他组件一样使用 `self.plugin` 入口，同时保留运行授权。事件目标授权不能访问另一个目标，调试平台调用仍为模拟。

不要将当前运行 ID 或上下文存储在共享组件实例上，也不要在处理器返回后从后台任务继续执行绑定到运行的调用。
