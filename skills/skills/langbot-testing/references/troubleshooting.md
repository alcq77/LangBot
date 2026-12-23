# 故障排查

故障排查条目现以结构化 YAML 的形式在 `../troubleshooting/` 下管理。确认新故障模式后，使用 `bin/lbs trouble add langbot-testing ...` 新增条目。

本 Markdown 文件为供人阅读的旧版摘要。自动化应优先使用 YAML 条目。

## plugin-runtime-timeout：插件运行时操作超时

结构化条目：`../troubleshooting/plugin-runtime-timeout.yaml`

日期：2026-05-16

### 症状

WebUI 能发送调试聊天消息，但机器人回复缺失或提示 `Agent runner temporarily unavailable`。后端日志可能包含 `Action list_plugins call timed out`、`Action list_runners call timed out` 或 `Action invoke_llm_stream call timed out`。

### 可能原因

旧 `langbot_plugin` 运行时进程在后端重启后仍然存活，或多个运行时进程同时活跃。后端正常运行，但插件操作没有收到有效响应。

### 修复

停止 LangBot 后端及任何孤立的 `langbot_plugin.cli` 运行时进程，视情况确认配置的后端 URL 未被占用或可达，再重新启动 LangBot。健康启动记录 `Connected to plugin runtime`，挂载 `langbot-team/LocalAgent` 并初始化默认 Agent Runner。

### 验证

运行流水线调试聊天提示词。UI 应显示机器人回复，后端日志应含 `Streaming completed`。

## proxy-env-mismatch：大小写代理环境变量不一致

结构化条目：`../troubleshooting/proxy-env-mismatch.yaml`

日期：2026-05-16

### 症状

外部模型调用超时，尽管代理看起来已经配置。检查环境发现大写代理变量使用 `127.0.0.1:7890`，而小写变量仍指向旧 WSL 网关，如 `172.30.144.1:7890`。

### 可能原因

不同库读取不同的代理变量名称。大小写值不一致时，模型或服务商调用可能使用错误代理。

### 修复

启动 LangBot 时使 `HTTP_PROXY`、`HTTPS_PROXY`、`ALL_PROXY`、`http_proxy`、`https_proxy`、`all_proxy`、`NO_PROXY` 和 `no_proxy` 的值保持一致。

### 验证

后端启动不应再显示旧代理地址，聊天调试应完成并显示机器人回复。

## mcp-stdio-args-not-applied：MCP Stdio 测试仅运行命令而未使用参数

结构化条目：`../troubleshooting/mcp-stdio-args-not-applied.yaml`

MCP 表单看起来可能填写正确，但后端日志显示不带参数的 `uv` 帮助文本或 `Connection closed`。确认命令和参数已正确拆分，再检查表单的测试处理器是否读取最新的 stdio 参数。

## survey-widget-blocks-debug-chat：调查控件遮挡调试聊天按钮

结构化条目：`../troubleshooting/survey-widget-blocks-debug-chat.yaml`

如果固定在右下角的元素拦截指针事件，使 Playwright 无法点击调试聊天的 `Send`，请先关闭或最小化调查控件，再继续浏览器测试。

## dynamic-form-missing-config-id：动态表单字段缺少稳定键

结构化条目：`../troubleshooting/dynamic-form-missing-config-id.yaml`

动态插件/Runner 模式项缺少 `id` 时，可能触发 React 唯一键警告。优先使用后端生成的稳定 ID，同时保留前端兜底键。

## pipeline-form-controlled-warning：聊天表单输入从非受控切换为受控

结构化条目：`../troubleshooting/pipeline-form-controlled-warning.yaml`

聊天编辑表单应将字符串字段初始化为空字符串，并在渲染输入之前为加载到的可空值提供默认值。

## marketplace-network-flaky：市场请求不稳定但插件数据仍可能加载

结构化条目：`../troubleshooting/marketplace-network-flaky.yaml`

市场图标、标签和推荐请求可能失败，但插件卡片已可见。先重试，后端组件接口仅用于确认安装结果。

## agent-runner-actor-context-fields：Runner 读取旧 actor 字段

结构化条目：`../troubleshooting/agent-runner-actor-context-fields.yaml`

若调试聊天失败且日志包含 `ActorContext` 缺少 `type` 或 `id`，请更新 Runner 代码，使用 v1 协议字段 `actor_type` 及 `actor_id`。

## ambiguous-runner-default-label：Runner 选择器显示多个 Default 选项

结构化条目：`../troubleshooting/ambiguous-runner-default-label.yaml`

保留 `metadata.name: default` 以维持稳定组件 ID，但面向用户的 `metadata.label` 应设置为服务商专属名称，如 `Dify` 或 `本地 Agent`。
