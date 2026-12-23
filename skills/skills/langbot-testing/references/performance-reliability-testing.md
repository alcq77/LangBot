# 性能与可靠性测试

当 QA 请求关注 LangBot 是否足够快、在负载下是否稳定、能否从受控故障中恢复时，使用本参考文档。

除非用例或套件明确说明，否则这些探针是手动/非必需 QA 关卡。
它们依赖实时本地后端、可变 QA 夹具及操作员选择的环境变量，
因此在假 Provider 隔离、所有权标记及清理就绪前，不要提升为必需 CI 检查。

## 范围

将 `skills/` 视为 QA 控制平面：

- 用例定义意图、就绪状态、阈值及必需证据。
- 探针脚本收集指标、跟踪、资源日志及制品。
- 报告将同一运行分类为 `pass`、`fail`、`blocked`、`env_issue` 或 `flaky`。

不要将 `skills/` 变为负载生成器或混沌引擎。
测试需要时从 `mode: probe` 用例调用针对性工具，例如 k6、Locust、pytest-benchmark、
Playwright 跟踪收集、Toxiproxy、Docker 或 Kubernetes 中断工具。

## LangBot 性能模型

对 LangBot 而言，性能是 LangBot 在外部系统周围增加的开销：

```text
LangBot overhead = end-to-end latency - provider latency - external tool latency - network/fault injection latency
```

分别测量用户体验和内部组成：

- WebUI 加载和交互延迟。
- Debug Chat 从发送到首个可见 token、以及从发送到完成的延迟。
- Chat、RAG、Plugin Runtime、MCP、Runner 和持久化各区段延迟。
- 队列等待时间、并发量、吞吐量、超时率及 p95/p99 延迟。
- 启动、插件安装、知识库摄入、迁移及恢复时间。

除非报告同时解释外部 Provider/工具/网络耗时，否则不要将单条消息往返时间报告为「LangBot 性能」。

## 证据契约

性能和可靠性用例应声明所需证据：

- `metrics`：机器可读的延迟、吞吐量、错误率或恢复指标，通常为 `metrics.json`。
- `resource_log`：CPU、内存、进程、连接、队列或文件描述符样本。
- `trace`：浏览器、HTTP、数据库或 Runtime 跟踪制品。
- `profile`：CPU、内存或火焰图分析制品。
- `backend_log`、`network`、`api_diagnostic` 和 `filesystem`：相关时提供辅助证据。

自动化应在可用时写入带以下字段的 `automation-result.json`：

```json
{
  "status": "pass",
  "reason": "Probe passed all thresholds.",
  "metrics_summary": {
    "langbot_overhead_p95_ms": 12.4,
    "error_rate": 0
  },
  "thresholds_summary": {
    "langbot_overhead_p95_ms": { "actual": 12.4, "max": 50, "pass": true }
  },
  "artifacts": {
    "metrics_json": "/path/to/metrics.json"
  },
  "evidence_collected": ["metrics", "filesystem"]
}
```

合成契约探针有助检查 QA 工具，但并非实时产品性能结果。
在用例标题、检查及报告中将其标为契约探针。

## 混沌及可靠性规则

混沌测试必须范围有限且可逆：

- 在 `fault_model_json` 中声明故障模型。
- 记录影响范围、目标组件、注入方式、持续时间及中止条件。
- 在用例中记录恢复检查和清理步骤。
- 将不可用依赖分类为 `env_issue`，除非目标行为是 LangBot 对该依赖故障的处理。
- 未获操作员显式批准，不要对共享或类生产实例运行破坏性故障注入。

推荐的首批故障模型：

- 假 Provider 端点超时或返回 HTTP 429。
- 本地实例中 Plugin Runtime 断开/重连。
- MCP stdio 服务器调用中退出。
- RAG 解析器夹具一次失败并在重试时恢复。
- 后端 API 端点经受控本地代理返回 5xx。

## 后端检查

通过[后端回归工具](../../../../tools/README.md)运行 Core 冒烟、负载、控制平面延迟及独立日志扫描。
对于面向用户的延迟，使用下文浏览器或 Debug Chat 关卡。

## Debug Chat 负载及假 Provider 基线

真实 Provider 负载检查前使用 `langbot-fake-provider-debug-chat-load`。
设置自动化启动本地 OpenAI 兼容假 Provider，将其注册为普通 LangBot Provider/模型，
配置 local-agent Chat，重置 Debug Chat，再经实时后端驱动并发 WebSocket 消息。

这不是模拟后端测试。它仍覆盖：

- Provider/模型持久化及 Runtime 重载；
- LiteLLM OpenAI 兼容 requester 路径；
- Local-agent runner 选择及 Chat 执行；
- Debug Chat WebSocket 适配器及广播行为；
- 后端并发、超时及错误率核算。

假 Provider 具有确定性，可通过 `LANGBOT_FAKE_PROVIDER_*` 变量注入受控延迟或故障，
故作为 LangBot 消息路径开销基线。
假 Provider 进程保留进程全局配置、请求计数器及近期请求历史；
串行运行假 Provider 探针，或为每次运行提供独立 Provider 实例。
针对同一假 Provider URL 的并发探针可能重置或重新配置彼此指标。

探针按请求使用唯一预期响应 token，因为 Debug Chat 将消息广播至同一会话的所有连接；
唯一 token 防止一个连接将另一连接的响应计作自己的响应。

使用假 Provider 时，报告还在 `metrics.json` 中提供 Provider 侧计时：

- `fake_provider.duration_ms` 和 `fake_provider.first_content_chunk_ms` 测量受控 Provider 本身。
- `provider_timing.send_to_provider_start_ms` 估计 Provider 接收请求前的 WebSocket 入口、
  Chat 分派、runner 设置及 requester 耗时。
- `provider_timing.provider_finish_to_ws_final_ms` 估计从 Provider 完成返回至最终 Debug Chat WebSocket 响应的路径耗时。
- 当挂钟时间戳能通过唯一预期响应 token 匹配时，
  `provider_timing.langbot_overhead_estimate_ms` 为这两个 LangBot 侧区段之和。

基线通过后运行 `langbot-fake-provider-debug-chat-slow-load`，保持相同实时后端路径，同时注入确定性流式延迟。
运行 `langbot-fake-provider-debug-chat-fault-recovery` 注入有界 HTTP Provider 故障，
要求观测到失败以及后续成功请求。
故障恢复用例刻意顺序执行，因为失败 Debug Chat 响应不携带可归因于某一并发连接的唯一成功 token。

通过 `langbot-debug-chat-isolation-gate` 单独运行 `langbot-fake-provider-debug-chat-cross-pipeline-isolation`。
当前 LangBot 发布版本可能因产品缺陷 [#2286](https://github.com/langbot-app/LangBot/issues/2286) 失败，
其中 Debug Chat 回复可能在后续消息覆盖单例 WebSocket 代理 Chat 状态后读取该状态。
将此失败视为产品修复的回归证据，而非假 Provider 延迟发现。

假 Provider 基线通过后使用 `langbot-space-debug-chat-concurrency-smoke`。
它运行刻意较小的真实 Space Provider 批次，报告用户可见延迟，而非纯 LangBot 开销。
在假基线显示同一症状之前，Space/模型/网络故障均是依赖问题。
若 Space 冒烟通过，但日志防护发现遥测发布 Traceback，
则单独分类为 `telemetry-proxy-noise`，而非清除代理或将 Debug Chat 路径视为失败。

常用命令：

```bash
rtk bin/lbs test run langbot-fake-provider-debug-chat-load --run-id langbot-fake-load-local
rtk bin/lbs test run langbot-fake-provider-debug-chat-slow-load --run-id langbot-fake-slow-local
rtk bin/lbs test run langbot-fake-provider-debug-chat-fault-recovery --run-id langbot-fake-fault-local
rtk bin/lbs suite run langbot-debug-chat-isolation-gate --run-id langbot-debug-chat-isolation-local --include-manual-check
rtk bin/lbs test run langbot-space-debug-chat-concurrency-smoke --run-id langbot-space-smoke-local
rtk bin/lbs suite run langbot-debug-chat-load-gate --run-id langbot-debug-chat-load-local --include-manual-check
```

## 关卡层次

使用能回答质量问题的最小关卡：

- `langbot-performance-contract-gate`：报告形状、阈值核算及故障分类的快速合成检查。
  无实时服务运行时适合提供 PR 反馈。
- `langbot-user-path-performance-gate`：浏览器可见用户路径性能，从 Chat Debug Chat 发送到可见完成的延迟开始。
  仅当浏览器配置及目标 Chat 就绪时运行。
- `langbot-debug-chat-load-gate`：手动 WebSocket Debug Chat 负载检查，
  从受控假 Provider 基线、慢 Provider、故障恢复配置开始，外加可选低流量真实 Space Provider 冒烟。
  共享 Provider URL 时串行运行假 Provider 用例。
- `langbot-debug-chat-isolation-gate`：手动跨流水线 Debug Chat 隔离回归关卡。
  当前发布版本可能因 #2286 失败；在产品修复落地前保持与正常负载关卡独立。

将环境诊断与产品回归分开。
例如，缺少 Python `socksio` 支持的 SOCKS 代理应通过 `bin/lbs env doctor` 修复或明确分类；
不要在报告中隐藏由此产生的后端 Traceback。

## Debug Chat 性能

`pipeline-debug-chat-performance` 复用浏览器 Debug Chat 自动化，
在 `automation-result.json` 中添加 `metrics.json`、`metrics_summary` 和 `thresholds_summary`。

当前指标：

```text
response_duration_ms = prompt send -> expected assistant response visible and stable
```

这是用户路径指标，而非纯 LangBot 开销。
若回归，在将全部耗时归因于 LangBot 前，
检查 Provider 延迟、模型路由健康、插件/Runtime 日志、WebSocket 行为及浏览器控制台/网络证据。

### 用户路径关卡运行手册

1. 启动后端及前端。前端必须通过 `VITE_API_BASE_URL="$LANGBOT_BACKEND_URL"` 启动，
   使浏览器 API 调用到达后端。
2. 运行 `node scripts/e2e/ensure-local-agent-pipeline.mjs --write-env`。
   设置刷新本地 QA 登录，跳过向导，准备 Debug Chat 的 Chat，
   扫描 Space 模型、测试候选、写入已测试回退模型，并将选定流水线/模型环境值写入 `skills/.env.local`。
3. 若设置返回 `env_issue`，先阅读 `model_tests` 和 Provider 错误。
   缺少 Space 密钥、Space 扫描失败或模型路由不可用不是 LangBot 性能回归。
4. 运行 `bin/lbs suite run langbot-user-path-performance-gate --include-manual-check`。
5. 将 `response_p95_ms` 解读为浏览器可见的发送至完成时间。
   其中包括 Provider 延迟；使用后端日志及模型测试证据区分 LangBot 开销与外部模型路由。

设置在生成的流水线配置保留 `max-round` 值，仅因为当前后端截断器仍直接读取此字段。
不要将其作为未来 local-agent 行为的质量要求。

## 运行首个关卡

从可复用套件开始：

```bash
rtk bin/lbs suite plan langbot-performance-contract-gate
rtk bin/lbs suite start langbot-performance-contract-gate --run-id langbot-perf-contract-local
```

先运行合成契约探针。
仅在所选后端/前端实例可访问且运行所有者接受任何故障范围后运行实时探针。
