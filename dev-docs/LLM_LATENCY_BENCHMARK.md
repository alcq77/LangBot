# LLM 请求层基准测试（2026-10-15）

本次受控测试未复现 LangBot 大幅变慢。预热后的请求准备耗时不到一毫秒；测得的大部分延迟发生在上游。
测试确实发现两个本地传输问题，已在本 PR 中修复。

## 方法

在一台 Windows 主机上，使用 Python 3.12.7、LiteLLM 1.88.1 和 OpenCode 2.0.16，通过同一个用户提供的 NewAPI 网关请求 `claude-haiku-4.5`。
每个客户端执行一次预热及六次正式测量的流式调用，交替采用全部六种客户端顺序。
合成系统前缀约 6,000 token。参数为 `temperature=0`、`max_tokens=256`、`stream=true`、`include_usage=true`，系统文本带临时缓存标记。未请求推理预算。

测量中继有意向三个客户端转发完全相同的序列化请求及请求头。替换 OpenCode 新增的 Agent/环境指令，并归一化 SDK 请求差异。
规范 SHA-256 为 `7834a66a188e70b4eb1b6234b3a14be4c66b8c72dd8a2c06395fe2505c1c371b`。
OpenCode 作为独立常驻服务运行，使用其[版本化会话 API](https://github.com/anomalyco/opencode/blob/v2.0.16/packages/protocol/openapi.json)。
进程启动及会话创建不属于预热后分发测量。

所有客户端共享中继的上游连接池。因此此实验隔离本地请求分发及上游响应时间，**不**比较各客户端独立直连服务商时的 TLS/代理行为。
也不包括完整机器人流水线、Runner/插件 RPC 或 OpenCode UI 渲染。无法据此判定所有生产部署中哪个应用更快。

## 结果

中位数，单位毫秒；每客户端六个测量样本：

| 客户端 | 分发至中继 | 首个内容 | 完整上游响应 |
| --- | ---: | ---: | ---: |
| 直接 HTTPX | 3.952 | 1119.541 | 2199.413 |
| LangBot Core 请求器 | 6.802 | 1089.092 | 2135.935 |
| OpenCode | 41.158 | 1104.020 | 2148.265 |

分发包括客户端准备及本地 HTTP 分发。首个内容与完成均使用相同中继边界，从分发开始测量；并非 UI 延迟。
LangBot 单独设置测点统计的准备耗时中位数为 **0.316 毫秒**，最大 **0.497 毫秒**。样本量较小且上游存在波动，不能将细微的 TTFT 差异解释为速度排名。

每个测量响应均报告 5,990 个输入 token、5,987 个缓存读取 token 及 109 个输出 token。这证明归一化的上游请求具有相同的预热缓存计量，而非每个客户端均原生转发缓存标记。
没有进行缓存未命中延迟比较或独立服务商路由验证。缺失的缓存计量以 null 表示，从不假定为零。网关可能自行进行路由、重试和缓存转换。

脱敏后的各样本与摘要位于
[llm-latency-2026-10-15.json](llm-latency-2026-10-15.json)。

## 已修复瓶颈

1. OpenAI SDK 在 `[DONE]` 处停止消费 SSE，而 HTTP 帧尚未到达 EOF，随后健康连接被丢弃。基线中继运行中，LangBot 的六个测量客户端连接均未复用；限定终止排空后，六个均复用。真实 TCP 回归测试也使用拆分终止标记和迟到用量数据复现此问题。OpenRouter 通用适配器已消费至 EOF。提前关闭及取消仍立即关闭。
2. 此主机上创建默认 HTTPX 客户端耗时 1,761 / 1,443 / 1,435 毫秒。每请求器连接池加载一个 TLS 上下文并在该客户端的代理挂载间共享后，测得连接池设置耗时降至 666 / 430 / 431 毫秒。证书加载现在移出事件循环。这些是本地设置测量值，并非声称 LLM 延迟有同等比例的改善。运行时延迟初始化与进程启动仍属于独立冷启动开销。
3. 高分辨率单调计时替代 Python 3.12 Windows 使用的低分辨率时钟。准备耗时不再误导性地舍入为零。通过 `transport_setup_ms` 单独暴露连接池初始化耗时。

中继套接字观察针对客户端至中继的连接。HTTPX 和 OpenCode 具有不同的 keepalive 策略，因此仅凭这些计数无法在客户端之间进行连接池排名。
共享中继也使本轮无法量化 SSE 修复带来的服务商侧握手节省。

## 复现

在已安装 LangBot 依赖的开发环境中，安全地设置环境变量 `LLM_BENCHMARK_API_KEY`，然后运行：

```sh
python scripts/probes/llm_latency_probe.py --opencode /path/to/opencode \
  --opencode-version 2.0.16 --base-url https://gateway.example/v1 \
  --model claude-haiku-4.5 --long-prefix --cache-control --rounds 6 \
  --output /path/outside/repository/latency.json
```

默认产生 21 次计费请求。`--mock` 改用合成本地 SSE，仍需要 OpenCode。`--baseline-no-drain` 禁用终止排空，用于传输回归比较。
测试工具仅记录散列与消息大小，不记录提示词正文或凭据，并终止自身隔离的 OpenCode 进程。
原始结果应置于仓库之外，因为包含已配置的网关 URL。其他 OpenCode 版本可能需要 API 调整。

对于未来报告的生产会话缓慢问题，应在收集这些请求器层测量值的同时，捕获实际流水线/Runner 耗时、流式模式、提示词大小、推理设置、缓存用量及网关路由。
