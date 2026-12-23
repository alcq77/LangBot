# 请求链验收（2026-10-15）

验收测试集启动隔离的 Core 进程、真实 SDK Plugin Runtime 进程及已打包的 Runner 插件。
通过应用使用的相同已认证 HTTP API 安装插件并创建服务商、模型及 Agent。随后 Agent 调试请求经过：

HTTP -> Core Agent 编排 -> Plugin Runtime -> 插件 SDK -> Runtime ->
Core 模型管理器/请求策略 -> LiteLLM/服务商 SDK -> HTTP/SSE 服务商。

断言覆盖插件返回值、捕获的服务商请求、TCP 断开及已持久化的 SQLite 监控记录。
没有以模拟替换请求器、操作传输、模型管理器或监控实现。

远端服务商为确定性本地 HTTP 服务器。它可重复注入故障及延迟；这些是真实进程/网络集成测试，**并非**声称已测试所有外部服务商。
真实 NewAPI 实验参见单独的[延迟基准](LLM_LATENCY_BENCHMARK.md)。

## 矩阵

Windows / Python 3.12.7 / LiteLLM 1.88.1 的测量结果：

- Core 与配套 SDK 提交 `c25ff9b`：**31 项通过**，严格关闭流，包括全部四个历史 API 用例（106.30 秒）。
- Core 与现有 SDK 0.7.11rc5 环境：**27 项通过，4 项 XFAIL**，对应已复现的 SDK 取消缺陷（107.61 秒）。
- 已发布稳定 SDK 0.7.11 也在此前 23 个用例的运行中复现取消缺陷。验证旧版及稳定版包装器完全相同。
- 针对性 Core 回归：Python 3.13.7 上 **371 项通过**，ResourceWarning 视为致命错误。
- SDK API 及流量控制回归：**507 项通过**。
- 现有真实 Runner 发现/编排/事件处理器 E2E：**3 项通过**。

| 范围 | 用例及证据 |
| --- | --- |
| 公开 API | Runner 及绑定调用的插件 API：消息、带用量的消息、数据块流及事件流；SDK 实体与嵌套用量不变 |
| 历史插件 API | 原样 SDK 0.5.8 代理及服务商消息实体，全部四个 API，不带 `run_id` 的普通调用 |
| 请求配置 | 已持久化默认值、调用覆盖、OpenAI 缓存键/保留、OpenRouter 数值推理预算及 Anthropic 缓存标记 |
| 请求头 | 显式应用归因及限定范围会话 ID 到达服务商 |
| 多模态/工具 | 图片 data URL 及函数模式在插件序列化及服务商转换后保留 |
| 重试/失败 | 503 后成功、`num_retries=0`、`max_retries=0`、401 不重试、首事件超时、总超时、空闲超时及内容之后的断连 |
| 恢复 | 每次故障后通过同一组运行中的进程成功请求 |
| 取消 | 提前关闭 Runner 与插件 API（含数据块及事件流）；服务商套接字关闭，下一次调用成功 |
| 推理 | 通过现有 `remove_think` 选项显示或隐藏推理内容；不支持的数值预算在 HTTP 请求前被拒绝 |
| 监控 | 完整缓存/推理用量、传输耗时及结构化错误持久化 |

历史 API 文件来自 SDK 标签 `0.5.8`，提交
`41e320b68e899a7b5e74cb48c5246f6ccbf9d73f`。
它们使用自己的消息序列化器及当前 Runtime 传输。
检查旧插件调用/响应兼容性；并非测试完整旧 Runtime 与当前 Core 联合运行。

## 完整链路暴露的缺陷

- 插件桥接将模型与调用策略层扁平合并，使已持久化的 `request_policy.retries` 覆盖调用的旧版零重试选项。现在 LLM 策略层单独解析；无关参数合并保持原样。
- 无 Runner/query 的普通插件调用返回内容却丢失用量。Core 现通过现有插件操作查询构建器创建可信的调用局部 query 进行计量。无公开载荷/签名变更。
- 已交付的 OpenRouter 请求器使用 OpenAI 元数据。数字预算选错映射，并且 LiteLLM 的 OpenAI 聊天适配器移除缓存标记。OpenRouter 聊天现使用自身协议适配器。嵌入/重排序路由不变，回归测试读取实际交付的请求器 YAML。
- 已发布 SDK 0.7.11 的多个公开代理包装器未管理内部流式生成器。Core 直接 TCP 关闭测试通过，但完整插件链不能及时取消上游请求。配套 [SDK PR #177](https://github.com/langbot-app/langbot-plugin-sdk/pull/177) 增加明确的生成器所有权，不改变签名、权限、操作载荷或错误转换。

**立即远程取消要求 SDK 0.7.12 或更高版本。** Core 现固定已发布 SDK 0.7.12，包含配套修复。
独立部署的 Runtime 及插件开发环境也需要修复后的 SDK。
E2E 测试集只对 SDK <=0.7.11 将已知关闭失败报告为 XFAIL。
设置 `LLM_E2E_REQUIRE_STREAM_CLOSE=1`，要求补丁 SDK 严格通过；更新 SDK 版本须无须此覆盖也能通过。
未提供已发布源码文件时，历史 API 检查显式跳过。

## 复现

```sh
python -m pytest tests/e2e/test_llm_request_chain.py -q --tb=short
```

对于历史 API 矩阵，将 SDK 标签 `0.5.8` 中下列两个未修改文件导出到临时目录，命名为 `legacy_api.py` 与 `legacy_message.py`，再将 `LLM_E2E_LEGACY_API_DIR` 设置为该目录绝对路径：

- `src/langbot_plugin/api/proxies/langbot_api.py`
- `src/langbot_plugin/api/entities/builtin/provider/message.py`

对于严格取消验收，在隔离测试环境安装配套 SDK，并在运行前设置 `LLM_E2E_REQUIRE_STREAM_CLOSE=1`。
现有 CI E2E 作业自动发现该测试模块。测试使用随机 localhost 端口、测试专用凭据及 pytest 临时数据目录，不影响应用数据及正在运行的用户实例。

## 限制

测试集不覆盖 IM 交付、浏览器渲染、外部服务商认证/计费、原生 Anthropic/Gemini 网络服务、Codex OAuth 或完整第三方 Runner 业务逻辑。
验证多模态/工具请求传输，而非图片理解或实际工具执行。原生 Codex、重试、推理、传输及插件回归也在针对性 Core 测试集中执行。
一次 Python 3.13 Windows 完整应用尝试在任何 LLM 请求前就启动超时，故完整进程验收采用 Python 3.12.7，而针对性 Core 回归采用 Python 3.13.7。
