# 共享运行时源码候选（SDK >=0.7.4）

本源码声明 `sharedRuntime: shared-runtime-v1` 与 `componentModel: stateless-v1`。
源码已按多租户契约审核；**未认证**，不声称通过真实租户验收。

- 配置（`max_content_length`、`language`、`model`）通过 `plugin.get_config()` 按事件读取。
  不将租户配置中的任何内容复制至插件、`URLDetector` 组件或模块全局变量。
  `max_content_length` 在进入获取流程前进行范围检查（`components/event_listener/url_detector.py`）。
- `initialize()` 仅附加日志记录器；不修改 SDK 进程全局设置，共享 worker 绝不会使用其他安装的设置初始化。

## 每个事件

- `URLDetector._handle_message` 为当前处理的事件解析最大内容长度、摘要语言及模型；未配置模型时，回退到该次调用 `plugin.get_llm_models()` 返回的第一个模型。
- `URLSummary.fetch_page` 将阻塞下载及 HTML 解析放在线程 worker 中执行（`loop.run_in_executor`），共享事件循环因此绝不会被阻塞。每次获取打开独立连接，并在所有退出路径上关闭。
  每事件循环最多有 `MAX_CONCURRENT_FETCHES` 个在途获取请求；等待槽位超过 `FETCH_SLOT_WAIT_SECONDS` 的调用会被拒绝，而非无限排队。
  槽位只有一个所有者：若执行器提交本身失败，由调用方释放；worker 线程实际结束后，在自身 `finally` 中释放。
  await 取消不会取消排队的执行器 Future（通过 `asyncio.shield` 等待），所以尚未开始的 worker 仍会运行并恰好释放槽位一次；仍在运行的 worker 绝不会被提前释放。
- `URLSummary.summarize` 在任务局部调用中使用 `invoke_llm`，因此模型权限来自活跃安装。回复通过每事件 `EventContext` 发送。

## 出站目标与大小策略（`safe_fetch.py`）

获取不再是直接的 `aiohttp` 调用；该模块在插件请求层强制实施认证要求：

- 仅接受 `http`/`https` URL；
- 插件自身解析主机，所有解析地址必须全局可路由（拒绝回环、链路本地、私有、组播、保留、未指定、NAT64/IPv4 映射形式），连接使用已验证的 IP，因此之后的 DNS 响应无法重新绑定；
- 手动跟随重定向，并对每一跳应用相同验证；
- 响应体按有界数据块读取：声明或流式获取的响应体超过 `MAX_RESPONSE_BYTES`，或解压后超过该上限时，中止获取且不缓冲；交给解析器的标记文本限制为 `MAX_PARSE_CHARS`；
- 整个操作拥有绝对截止时间与协作式停止标志，覆盖 DNS、连接、TLS 握手、状态/头部解析及响应体：其中任一触发时，watchdog 线程关闭套接字，因为套接字超时只限制相邻两次读取之间的空闲时间。所有退出路径均关闭套接字；
- 每个带截止时间限制的 DNS 查询均在固定解析器 worker 池内运行，拥有固定在途预算（`MAX_DNS_WORKERS` 个线程、`MAX_DNS_OUTSTANDING` 个正在运行及排队的查询）：等待者超时或取消时，查询保留预算槽位，直到 `getaddrinfo` 实际返回，因此绝不会提前释放预算或在池外积累；预算耗尽后，新查询以 `ResolverBusyError` 拒绝，而非启动另一线程或无限排队；
- 中止、超时或截断响应绝不会作为文档返回：所有退出路径重新检查停止标志及截止时间（已关闭套接字可能表现为正常 EOF），响应体短于其声明 `Content-Length` 时抛出 `TruncatedResponseError`，而非进入解析；
- 套接字直接打开，因此不查阅代理环境变量或 netrc 凭据，TLS 保留默认验证上下文（主机名 + CA 存储），而非禁用；
- 每个 URL 在进入错误消息、异常（包括链式原因）或日志行前，均移除用户信息、查询字符串及片段。

## 标识

不推导任何上游或租户标识；插件不保持每用户状态，也不调用标识范围的 Host API。

## 测试

`tests/test_shared_runtime.py` 使用真实 SDK `bind_invocation(...)` 和 `InstallationBinding`，通过两个不同 `InstallationBinding` 值驱动同一插件/组件对象图，并断言按事件解析内容长度、语言和模型。

`tests/test_outbound_safety.py` 针对本地 HTTP 服务器驱动真实获取路径，覆盖阻塞性发现：
非公开目标及非 HTTP(S) 协议在建立连接前被拒绝、重定向重新验证、连接使用验证后的 IP、TLS 保留默认验证上下文、超大/压缩响应体在上限处截断、解析输入受限、获取在事件循环之外运行且在途获取数量有限、停止标志及绝对截止时间结束未发送完整状态行的下载、排队时取消的获取及失败的执行器提交仍恰好释放槽位一次、仍运行的 worker 不被提前释放，以及没有任何错误消息、日志记录或 traceback 重复 URL 的用户信息、查询或片段。
同时证明解析预算独立于等待者：超时查询不会释放预算；耗尽时进一步查询被拒绝（`ResolverBusyError`）；预算仅在查询实际结束后恢复，且反复超时期间池始终符合固定 worker/队列上限。
页面内容由本地提供；无需服务商账户。

## 已知限制

- 获取与摘要依赖 Host 模型及网络。
- 解析器始终未响应的 DNS 查询无法被终止，因此获取到达截止时间时返回，而查询仍运行。
  查询在上述固定解析池内运行，并保持预算槽位直到解析器真正返回。反复的截止时间/取消超时会填满池固定预算，而不增加进程线程数；后续查询因 `ResolverBusyError` 被拒绝，直至有槽位释放。
  得到解析器响应的查询复用同一组有界 worker（空闲池最多有 `MAX_DNS_WORKERS` 个线程）。
  插件强制自身目标及大小策略，但部署仍**应**实施出站策略作为纵深防御。
- 不声称已认证；仍需独立审核及双 Workspace 调用验收。
