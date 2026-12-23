# LLM 请求策略及诊断

Core 负责聊天调用的截止时间和重试决策。
已有 SDK 的 `Message`、`MessageChunk`、invoke-with-usage 和 stream-usage 数据形状不变。
无需升级 SDK 或 Runner。
该策略不添加自动工具重放、模型回退、密钥轮换或嵌入/重排序重试。

公开 API 仍与已有插件兼容。
完整链路测试发现 SDK <=0.7.11 中已有的提前关闭缺陷：
通过公开插件/Runner 封装器及时远程取消需要 SDK 0.7.12 或更新版本，
该版本包含 [SDK 修复](https://github.com/langbot-app/langbot-plugin-sdk/pull/177)。
Core 现固定 0.7.12；独立部署的 Runtime 和插件开发环境也必须安装包含该修复的版本。
受测版本及范围见[端到端验收结果](LLM_REQUEST_E2E.md)。

## 配置

实例默认值位于 `data/config.yaml` 的 `llm_request_policy` 下；编辑后重启 Core。
在已有模型高级参数（`extra_args`）中持久化模型专属覆盖值。
Runner 可通过已有调用级 `extra_args` 参数覆盖：

```json
{
  "request_policy": {
    "retries": 1,
    "total_timeout": 180,
    "first_event_timeout": 60,
    "stream_idle_timeout": 45,
    "connect_timeout": 10,
    "read_timeout": 120,
    "write_timeout": 30,
    "pool_timeout": 10,
    "backoff_base": 0.5,
    "backoff_max": 8,
    "attribution": true,
    "conversation_header": null
  }
}
```

优先顺序从低至高为实例/requester 默认值、模型额外参数、调用额外参数。
各层内，`request_policy.retries` 覆盖旧版 `num_retries` / `max_retries`。
零禁用重试。旧版数字 `timeout` 设置读取、首事件及空闲超时；不延长总截止时间。
超时单位为正有限秒数；重试次数必须是 0 至 5 的整数。
未知策略键被拒绝。调用上游前移除策略键。

默认重试次数为**零**，总超时 300 秒，首事件及空闲超时 120 秒。
重试退避采用指数全抖动；
`Retry-After` 秒数或 HTTP 日期仅在剩余总预算内遵守。
额度、认证及非法请求失败不重试。
Core 为托管调用禁用 LiteLLM 和 Provider SDK 的重试。
网关内部仍可能重试；单独配置其预算。

任意原始上游事件（包括推理/控制/用量）之后停止重试；
对于无原始观测能力的旧版适配器，则在首个产出分块后停止重试。
取消传播且关闭自有流。
总截止时间也包含下游消费时间，但生成器在 yield 暂停时 Core 不取消消费者；
在下一次拉取时强制过期。
传输连接/读/写/池限额应用于 LiteLLM 和原生 Codex HTTP。
旧版第三方 requester 接收 Host 级截止时间，但仍负责自身内部传输配置及内部重试。

## 诊断及用量

HTTP 监控及 `get_monitoring_records(kind="llm_calls")` 返回附加的 `details`，
包含 `timing`、完整 Provider `usage` 及结构化 `error`。
较旧记录详情为空。已有顶层 token 计数器保持完整。
迁移 `0038_llm_call_details` 增加可空 JSON 列并保留原有行。

计时偏移采用高精度单调时钟，以自调用开始的毫秒数表示：

| 字段 | 含义 |
| --- | --- |
| `request_prepared_ms` | 首次尝试已完成请求构建 |
| `request_started_ms` | 首次适配器调用网络 SDK；非套接字级时间戳 |
| `response_open_ms` | SDK 返回响应/流对象 |
| `first_event_ms` | 首次解析上游流事件，包括推理/控制 |
| `first_reasoning_ms` | 支持时的首个上游推理增量 |
| `first_content_ms` | 首个上游内容增量；内联 think 标签仍可能属于内容 |
| `first_visible_chunk_ms` | 首个非空规范化分块；可能含显示的推理 |
| `response_completed_ms` | Host 完成响应消费 |
| `total_ms` | 调用耗时，不含后续监控写入 |
| `attempts`、`retry_wait_ms` | Host 尝试次数及总退避等待 |
| `preparation_ms` | 跨尝试累计 LiteLLM 请求构建时间 |
| `transport_setup_ms` | 累计托管 HTTP 池获取，包括首次使用的 TLS 设置 |
| `preparation_cache_hits` | 重试调用中复用的消息准备结果 |

缺失字段表示未观测或未设观测点，而非零延迟。
Core 不将这些测量标记为仅网络 TTFT。
若提供，用量保留嵌套缓存及推理数量、成本和 Provider 专属计数；
缺失的上游核算无法重建。
保留取消/失败之前收到的部分用量。不提前发送伪造的用量事件。

`RequesterError` 保留旧版字符串表示，并添加 `code`、`status_code`、`retryable`、
`retry_after`、`request_id`、`phase` 和 `as_dict()`。
原生 Codex 错误保留现有 ValueError/HTTP 错误契约。
旧版 SDK 错误传输不变；Core 监控中提供结构化诊断。
元数据绝不整体复制上游错误正文或请求/响应头。
LiteLLM 错误转换器不包含 requester 专属原始错误字符串。

## 应用及会话请求头

直接 OpenRouter 请求自动接收：

```text
HTTP-Referer: https://langbot.app
X-OpenRouter-Title: LangBot
x-session-id: lb-<opaque scoped hash>
```

已有模型/调用 `extra_headers` 中的请求头优先，不区分大小写。
旧版 `X-Title` 得到尊重。设置 `attribution: false` 禁用自动应用归因（显式请求头保持不变）。
检测使用确切 `openrouter.ai` 主机名，或无覆盖 base URL 的 OpenRouter requester；
任意网关主机不会继承 OpenRouter 标识请求头。

会话哈希包含 Workspace、机器人、流水线和会话标识；
跨轮次稳定，不同作用域间不同。这是假名化，并非声称加密匿名化。
没有会话上下文的调用省略生成的会话请求头。
不发送提示词、原始用户 ID 或群组 ID。

`x-langbot-conversation-id` 是自定义约定，**不是有文档说明的通用 Provider 标准**。
OpenRouter 文档记录 `x-session-id`（或优先的正文 `session_id`）。
LiteLLM Proxy 文档记录 `x-litellm-session-id` 及供应商会话请求头。
对网关显式配置 `conversation_header`：

```json
{
  "request_policy": {"conversation_header": "x-litellm-session-id"},
  "extra_headers": {
    "HTTP-Referer": "https://langbot.app",
    "X-OpenRouter-Title": "LangBot"
  }
}
```

支持的生成请求头名称为 `x-session-id`、`x-litellm-session-id` 和 `x-langbot-conversation-id`。
最后一种面向已配置消费该自定义请求头的网关；
不要预期自动路由或缓存收益。

New API 可能提供自身 OpenRouter 归因并过滤/覆盖客户端请求头。
配置显式渠道转发/覆盖规则并验证出站请求。
向 New API 发送请求头并不能证明 OpenRouter 收到它。
实现期间检查的本地 `langbot-new-api` 快照以 New API 覆盖归因；
上游 main 在其出站请求头为空时使用默认值。
此变更不修改或部署任一网关。

2026-10-15 检查的来源：

- https://openrouter.ai/docs/app-attribution
- https://openrouter.ai/docs/guides/best-practices/prompt-caching
- https://docs.litellm.ai/docs/proxy/request_headers
- https://docs.litellm.ai/docs/routing
- https://github.com/QuantumNous/new-api/blob/main/relay/channel/openai/adaptor.go
- https://github.com/QuantumNous/new-api/blob/main/relay/channel/api_request.go

## 连接及准备复用

已初始化 OpenAI 兼容、OpenRouter 及原生 Codex requester 按 Runtime Provider 持有惰性 HTTP 池。
密钥、请求头及超时预算保持请求局部。
池最多 100 个连接，含 20 个空闲 keepalive 连接，空闲过期 30 秒。
Provider 退役时拒绝新租约，并在现有流完成或取消后关闭池。
原生 LiteLLM Provider 保留自己的传输处理；
自定义 LiteLLM 传输/TLS 设置、显式调用方客户端及重定向模型路由均保留。
OpenRouter 上没有前缀的 OpenAI 名称保留 LiteLLM 的替代路由；
使用 OpenRouter 完全限定名称，例如 `openai/gpt-4o`。

每个池在 worker 线程中一次加载 TLS 上下文，保留 HTTPX 证书和代理环境设置。
并发初始化串行化；证书加载期间取消或退役不会创建 HTTP 客户端。

OpenAI 兼容流在 SSE `[DONE]` 记录后排空 HTTP 帧（最多 50 ms / 64 KiB），
使 SDK 能将健康连接返回池。
提前关闭及取消绝不触发此排空；`[DONE]` 之前的迟到用量仍可用。
OpenRouter 已在通用适配器中消费 EOF。
Codex 在完成事件后短暂排空 HTTP 尾部（最多 50 ms），以释放健康连接供复用。
未完成/已取消流被关闭。
能力查询使用有界 requester 局部缓存（128 条目，五分钟）。
仅允许重试的调用内部复用消息/工具转换，各次尝试使用独立副本。
不跨调用缓存会话内容。token 计数在应用执行器执行，而非阻塞事件循环。
这些可降低本地开销；不保证更快的上游推理或缓存命中。

## 统一思考预算

已有强度档位和 Runner/SDK 签名不变。
模型 `reasoning_config` 接受可选正整数 `budget_tokens`：

```json
{"reasoning_config": {"level": "enabled", "budget_tokens": 2048}}
```

旧 SDK 可在已有调用 `extra_args` 内发送相同对象。
优先顺序从低至高为持久化模型配置、模型 `extra_args.reasoning_config`、
调用 `extra_args.reasoning_config`、已有 Runner 覆盖。
每个对象替换前一个；Runner 强度覆盖清除低优先级预算。
带预算且省略 `level` 表示 `enabled`。
预算不能与强度档位、`disabled` 或原生思考参数组合。
不支持的预算在网络调用前失败；绝不无声转换为强度档位。

数字预算映射至 Anthropic `thinking.budget_tokens`、Gemini 2.5 思考配置、
支持的 Qwen `thinking_budget` 或 OpenRouter `reasoning.max_tokens`。
直接 OpenAI/Codex 及仅自适应 Claude 模型保留基于强度的控制。
查询 `reasoning_capabilities.budget_tokens` 以获取 Core 接受的界限；
上游模型/网关可能施加额外限制。
对于无原生数字支持的模型，OpenRouter 可能将数字预算转换为强度。
直接 Anthropic 调用需要显式 `max_tokens` 大于预算；Core 绝不无声提高输出限制。
已有 UI 强度选择器不变；数字预算可通过模型 API 或额外参数配置。

## 提示词缓存

默认行为仍由 Provider 控制。
`extra_args.prompt_caching` 为仅 Core 对象，在发送请求前移除。
调用级对象替换模型级对象。无本地生成响应缓存。

```json
{"prompt_caching": {"mode": "openai", "retention": "in_memory"}}
```

OpenAI 模式在会话上下文存在时添加不透明的会话及模型作用域 `prompt_cache_key`。
`retention` 可选（`in_memory` 或 `24h`），必须由目标模型/网关支持。
原生显式 `prompt_cache_key`、`prompt_cache_retention` 及更新的 `prompt_cache_options` 优先。
路由键是提示，而非缓存命中保证；当前模型可能自动路由缓存或使用更新原生选项。
此模式支持 OpenAI 兼容/OpenRouter OpenAI 模型；通过网关转发必须单独验证。

```json
{"prompt_caching": {"mode": "anthropic", "ttl": "5m"}}
```

Anthropic 模式支持原生 Claude 和 OpenRouter Claude。
它向前导 system/developer 前缀中的最后一个文本块添加一个临时断点，
不重排工具/历史或标记用户消息。
TTL 为 `5m`（默认）或 `1h`。
存在任意原生 cache-control 标记时，Core 保留而不再添加。
没有合格前缀时，不插入标记。
Provider 最小前缀长度、TTL 定价及资格条件仍适用。
显式 `provider_default` 不添加字段。
Codex 受限 Responses 正文不接受此缓存对象；保留已有服务器托管缓存行为。
Gemini 显式缓存资源创建/生命周期及通用 Responses 迁移不属于此批次。

2026-10-15 检查的参考资料：

- https://developers.openai.com/api/docs/guides/prompt-caching
- https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- https://platform.claude.com/docs/en/build-with-claude/extended-thinking
- https://ai.google.dev/gemini-api/docs/generate-content/thinking
- https://openrouter.ai/docs/guides/best-practices/reasoning-tokens

实测结果及限制见[延迟基准](LLM_LATENCY_BENCHMARK.md)。
