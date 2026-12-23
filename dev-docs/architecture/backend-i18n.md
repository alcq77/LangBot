# 后端消息语言

Workspace 设置提供统一的 **Workspace 语言**，独立于各成员的 WebUI 语言。
它决定 LangBot 自有 API 业务错误、模型错误前缀、流水线默认通知及国际化平台回复。
支持的语言环境为 `en_US`、`zh_Hans`、`zh_Hant`、`ja_JP`、`es_ES`、`ru_RU`、`th_TH`、`vi_VN` 和 `pt_BR`。
未设置的 Workspace 默认使用英语。不会改写已有自定义消息及历史记录。

## 存储及边界

`pkg/i18n/workspace.py` 将 `message_language` 存储于现有 `WorkspaceMetadata` 中，无须数据库迁移或实例级配置。读写采用租户范围内的工作单元。
GET/PUT `/api/v1/workspaces/current/language` 需要 `workspace.view` / `workspace.update`；对应 MCP 工具为 `get_workspace_message_language` 和 `set_workspace_message_language`。

经过认证的 Workspace 优先于浏览器 `X-LangBot-Language` 请求头。
该请求头只为仅账户相关或未认证的响应提供显示语言，绝不选择租户。
HTTP、MCP、流水线及适配器边界设置 ContextVar，使并发 Workspace 不共享语言。
适配器 SDK 线程回调使用所属机器人缓存的 Workspace 语言，绝不使用调用请求的语言。

每个应用的缓存最多保存 256 个 Workspace 的数据 30 秒。本地写入立即更新缓存；其他进程在过期后的下一个异步消息/请求边界刷新。
正在运行的操作保持选定语言。同步 SDK 回调使用最近一次加载的值。

## 流水线覆盖

输出 `misc` 部分接受这些可选字符串设置：

| 设置 | 默认用途 | 占位符 |
| --- | --- | --- |
| `failure-hint` | 请求/Runner 执行失败 | 无 |
| `rate-limit-hint` | 达到速率上限 | 无 |
| `content-filter-hint` | 消息被内容过滤器拒绝 | 无 |
| `content-filter-error-hint` | 内容检查失败 | 无 |
| `tool-call-hint` | 工具调用通知 | `{tools}` |
| `knowledge-retrieval-hint` | 知识检索活动通知 | `{name}` |
| `runner-not-found-hint` | 配置的 Runner 缺失 | `{runner}` |
| `runner-not-authorized-hint` | Runner 授权失败 | 无 |
| `runner-unavailable-hint` | Runner 暂不可用 | 无 |

空白值继承 Workspace 翻译。自定义文本按字面输出，仅替换文档定义的占位符。
之前交付的 `failure-hint` 值 `Request failed.` 也继承语言；避免数据迁移。
现有输出开关（包括工具调用可见性及异常处理）保持原行为。

## 添加消息

流水线输出 `misc.activity-enabled` 启用顺序发送的 Host 活动通知。
`activity-show-source` 可选包含翻译后的来源类别及已知来源名称。
`activity-knowledge` 与 `activity-tool` 默认为 true，分别控制通知而不改变执行。
工具调用与嵌套知识检索发出独立通知，不做插件专属抑制。
默认工具使用 🛠️，检索使用 🔍；自定义文本保持原字面内容。
每个真实操作发出独立通知，包括名称重复的操作。由查询拥有的锁将发送串行化；等待完成的发送具有有界超时，取消会传播。
发送使用已解析的机器人提及及引用策略，并在发送前立即重新检查 Workspace 执行绑定。
企业微信使用非终态进度更新；流水线终态中断显式关闭流。
通知绝不进入模型历史或最终答案数据块。启用后替代旧版 `track-function-calls` 输出。
显式 false 禁用通知；仅在没有新总开关的配置中保留旧行为。

活动通知仅适用于 Chat，使用 `output.misc`。编排为独立 Agent 绑定禁用活动通知。
旧版 Agent `config.activity` 与工作流图/节点的活动设置被忽略。
工作流进度使用显式回复步骤；调试及事件执行记录仍可用。飞书/Lark 流式通知复用回复卡片；最终答案内容替换进度文本。

使用 `pkg.i18n.t()` 并提供稳定英文模板与命名参数。向全部九个 JSON 目录添加相同键及占位符。
目录一致性测试检查完整性及格式。`pipeline_notice()` 处理可配置通知。
API 响应边界的精确别名覆盖旧版业务措辞；不要针对任意错误文本添加子串替换。

仅中国地区适配器、字段验证诊断、原始服务商/插件错误、traceback、协议值及机器可读状态码均不属于此翻译层。
其值仍用于诊断及互操作。模型错误翻译 LangBot 的类别/前缀，同时保留上游详情。
插件编写的内容必须使用插件自身的本地化。系统提示词及用户编写的内容不翻译。

语言环境 JSON 文件包含在 Python 包数据中。针对性覆盖位于 `tests/unit_tests/test_backend_i18n.py`、Workspace HTTP 集成测试及
`web/tests/e2e/workspace-language.spec.ts`。
