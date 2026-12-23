# Runner 示例工坊

[简体中文](README.zh-CN.md)

面向 LangBot 4.11 的完整、确定性的 **Runner** 示例。
直接运行插件 Python 处理函数，无需模型、API 订阅或额外运行时依赖。
本示例面向开发者，适用于 `dev/4.11.x` Host 和 SDK；
不能在缺少 `Runner` 的旧版 SDK 上运行。

## 两个可选组件

| 组件 | 事件 | 行为 |
|---|---|---|
| 社区助手 | 成员加入/离开、收到消息/反应、反馈、好友申请 | 类型化处理函数、资料查询、回复、分支、进度及错误 |
| 事件观察员 | `*` | 记录摘要及可选类型化载荷的回退 `EBAEvent` 处理函数；从不调用工具 |

安装插件**不会**激活任一组件。创建处理器配置，在详情页顶部选择组件并保存。
在机器人「插件处理器」下添加配置并保存；声明的事件会自动投递。
订阅与主 Agent/流水线路由并行且独立运行，一位订阅者失败不会阻止其他投递。
观察员只接收显式绑定机器人的事件。旧版 Pipeline `EventListener` 钩子保持不变。

## 安装与试用

1. 使用运行中的 LangBot 4.11 Host 及配套 Plugin Runtime。
2. 在此目录使用该 SDK 执行 `lbp build`。软件包写入
   `dist/langbot-team-RunnerDemo-0.2.1.lbpkg`。
3. 在 LangBot 中通过**添加扩展 → 本地插件安装**上传软件包。
4. 创建两个**插件处理器**配置。在各详情页的组件选择器中选择**社区助手**或**事件观察员**。
5. 打开右侧**配置**标签，自定义设置并保存。
6. 使用页面内的事件调试器，从示例文件选择事件类型，将编辑器切换为**完整 JSON**，
   只粘贴其 **`data` 对象**。外层 `{ "event_type": ..., "data": ... }` 是 HTTP 调试请求载荷。
7. 点击**运行测试**。插件真实执行；平台动作使用 Mock。
   检查日志、动作参数/结果、运行状态及耗时。

要接收真实平台事件，请将处理器配置绑定到机器人。也可以直接从机器人绑定对话框创建配置。
这时社区助手的回复会真实发送。反馈/反应/好友申请处理函数只记录日志；
本示例从不自动批准好友申请。

## 场景

`examples/scenarios.json` 枚举了 12 个可复制的 HTTP 调试载荷。

| 文件 | 预期结果 |
|---|---|
| 01-member-joined | 查询事件发起者 → 查询群组 → 欢迎回复；跟踪 3 个动作 |
| 02-member-left | 警告日志；仅在启用退群通知时回复 |
| 03-help | 列出可用 `/demo` 指令 |
| 04-profile | 查询事件发起者及群组，随后确认完成 |
| 05-slow | 在配置的延迟期间记录三条进度日志，随后回复 |
| 06-failure | 默认仅警告；开启故障演示后，产生错误日志及失败运行 |
| 07-feedback | 分类负面反馈；警告及详情，不回复 |
| 08-reaction | 记录添加/移除的反应；不回复 |
| 09-friend-request | 记录请求及人工审核警告；不批准 |
| 10-observer-custom | 观察员处理 `platform.specific`；启用载荷日志以查看自定义字段 |
| 11-echo-with-image | 回显 Unicode 文本；记录图片类型而不下载 |
| 12-ignored-message | 普通非指令消息不回复即完成 |

可选查询失败记录为失败动作及警告日志。欢迎流程使用事件自身数据继续。
回复失败会传播并导致运行失败，保留此前日志。

## 配置

社区助手设置：输出语言、欢迎文案、指令前缀、退群通知（默认关闭）、
演示延迟（默认 600 ms，限制为 0–2000）和主动故障（默认关闭）。
`/demo fail` 是显式测试钩子，不是随机错误。
欢迎文案按配置原样使用，切换输出语言时不会自动翻译。

观察员设置：输出语言及载荷日志（默认关闭）。
载荷日志包含类型化事件数据，但不含原始平台对象。

## 共享运行时认证配置

RunnerDemo 声明 `execution.sharedRuntime: shared-runtime-v1`，
其运行时模块不包含进程级或可变模块状态；配置及单次运行数据保留在 `RunnerContext` 上。
`tests/test_shared_runtime.py` 在本地用已发布 SDK 复现双绑定证据：
一个真实 worker（`PluginRuntimeController` + `RunnerDemo` 实例 + 每个组件一个实例）
分别以 workspace-A/installation-A 和 workspace-B/installation-B 挂载两次，
两个安装通过 `community` 组件并发驱动，使用不同的配置、事件及结果。
同一测试摘除一个安装并检查另一对象图仍存活，因此退化为每个安装独立对象图会导致测试失败，
而非在未实际验证时通过。只有 Host/后端 RPC 响应使用夹具。
本地 `lbp build` 归档仍未签名，也没有认证注释。
Space 审批是独立关卡，可以签发并签名认证信封；本仓库不声称获得该审批或证书。

## 开发和可重复验证

```bash
# Use the matching SDK environment first.
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
lbp build

# Optional: install and run all examples through the real Host HTTP API.
# Use a token or API key with resource manage and operate permissions.
export LANGBOT_API_KEY='your-key'
python scripts/smoke.py --base-url http://127.0.0.1:5399
```

可用 `LANGBOT_TOKEN` 替代 API 密钥；可选设置 `LANGBOT_WORKSPACE_ID`。
冒烟测试脚本安装软件包，创建/复用两个命名明确的演示配置，设置参数，执行 12 个场景，
并验证调试回复使用 Mock。它故意创建一个失败运行，然后在 `finally` 中关闭故障选项。
为演示配置开启退群通知和观察员载荷日志。不创建 Bot 绑定。
回执写入已忽略的 `data/smoke-results.json`；始终不保存凭据。
重复运行会增加另一组运行记录。

## 源码映射

- `components/runner/community.py`：类型化 `@self.handler(...)` 示例。
- `components/runner/observer.py`：通用事件回退处理函数。
- 对应 YAML 文件：独立组件配置、事件声明及权限。
- `tests/test_processors.py`：全部样例、跟踪配对、故障处理、Unicode 及配置隔离。
- `tests/test_shared_runtime.py`：具有两个安装绑定的真实 SDK worker，验证对象图标识、每绑定配置/结果、槽位摘除。
- `scripts/smoke.py`：实际软件包安装及 Host/Runtime 集成检查。

组件 API 暴露 `ctx.event`、`ctx.config`、`ctx.run_id`、`ctx.log()`、
`ctx.reply()` 和 `ctx.get_available_tools()`。
平台与 LangBot API 使用 `self.plugin` 并自动保留调用授权。
无需构造旧版 Pipeline Query 或 Agent 循环；处理函数返回即结束该次调用。

## 完整事件矩阵

创建专用**事件观察员**配置，开启载荷日志且不绑定 Bot。
使用与上述相同的认证环境运行：

```bash
python scripts/event_matrix.py --base-url http://127.0.0.1:5399 --processor-id YOUR_PROCESSOR_UUID
```

`examples/event-matrix.json` 覆盖全部 17 种标准事件的最小及填充载荷、
八个额外变体（包括空消息/纯图片消息、反馈值及临时禁言）以及六个非法输入：共 48 项。
脚本检查类型化载荷保留、每个合法输入恰有一次已完成运行、
持久化运行状态、无动作调用及非法输入被拒绝。
它添加调试运行记录，并将回执写入已忽略的 `data/event-matrix-results.json`。
不安装插件或修改绑定。这验证 Host/Runtime 处理路径；
平台专属事件支持及实际投递仍须针对每个适配器验证。

观察员声明 `usages: [agent, event]`，可由 Agent 或插件处理器选择。
社区助手声明 `usages: [event]`。两者使用相同的 Runner 上下文和事件处理函数。
