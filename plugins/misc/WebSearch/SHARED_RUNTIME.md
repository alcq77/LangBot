# 共享运行时源码候选（SDK >=0.7.4）

本源码声明 `shared-runtime-v1` 与 `stateless-v1`。尚未认证，不声称通过真实服务商验收。
认证还要求独立审核、签名方批准及双 Workspace 调用验收。

- `spec.config` 为空；工具从参数推导所有内容。不读取、缓存或在组件对象上保留配置。
- 整个 `mux.process` 调用在 worker 线程运行，因此阻塞获取/解析无法使共享事件循环停滞。
  每事件循环最多有 `MAX_CONCURRENT_FETCHES` 个在途获取请求，调用等待空闲槽位最多 `FETCH_SLOT_WAIT_SECONDS`；取消调用会设置结束 I/O 的停止标志。
  槽位只有一个所有者：执行器提交失败时由调用方释放，worker 线程实际退出后在自身 `finally` 中释放。
  await 取消不能取消排队的执行器 Future（通过 `asyncio.shield` 等待），因此尚未启动的 worker 仍运行并恰好释放槽位一次；仍运行的 worker 绝不提前释放。
- 不存在以绑定为键的缓存或分离任务，因此 `on_installation_revoked()` 无须释放任何内容。

## 站点适配器

`components/tools/sites/model.py` 保留模块级 `__site_adapters__` 注册表。
它只保存导入时由 `@site(...)` 装饰器注册的制品级数据：每个条目为 URL 正则表达式和类引用。
不含租户、Workspace 或安装数据，这符合无状态组件契约对进程级缓存的要求。

所有适配器保持同步，通过 `SiteAdapterBase.get_html` 获取，其委托给 `components/tools/sites/safe_fetch.py`。
此处允许如此，因为完整 `mux.process` 适配器分发（注册表查找、获取、解析）由工具在线程 worker 中执行；没有适配器代码在事件循环上运行。
适配器包括：

- `SiteAdapterBase`：此修订版本用于所有 URL 的通用兜底。
- `GithubRepoSiteAdapter`、`GithubUserSiteAdapter`：在 `sites/github/` 下通过 `@site(...)` 定义，但当前注册表不导入该包，因此不在运行时注册（保留既有行为）。

## 出站目标与大小策略（`safe_fetch.py`）

获取不再是直接的 `requests.get`；该模块在插件请求层强制认证要求：

- 仅接受 `http`/`https` URL；
- 插件解析主机，每个解析地址必须全局可路由（拒绝回环、链路本地、私有、组播、保留、未指定及 NAT64/IPv4 映射形式），并连接到已验证 IP，因此后续 DNS 响应无法重新绑定；
- 手动跟随重定向，每一跳应用相同验证；
- 响应体按有界数据块读取：声明或流式响应体超过 `MAX_RESPONSE_BYTES`，或解压后超过此限时中止获取，不缓冲；交给 BeautifulSoup 的 HTML 限制为 `MAX_PARSE_CHARS`，并限制提取标题/摘要长度；
- 读取的*编码后*字节也有上限：累计预算 `MAX_RESPONSE_BYTES +
  64 KiB` 阻止分块或无长度的对端在第一个压缩成员结束后继续传输字节；解码器显式跟踪 zlib 流末尾，只支持一个 gzip/deflate 成员，后续字节抛出 `TrailingDataError`，而不是留在 `unused_data` 中；达到 EOF 的解压器绝不会再次接收数据，在结束标记前停止的流抛出 `IncompleteCompressedStreamError`，因此在响应体成为文档前已验证 gzip CRC32 / zlib Adler-32；
- 整体操作具有绝对截止时间及协作式停止标志，覆盖 DNS、连接、TLS 握手、状态/头部解析及响应体；任一触发时 watchdog 线程关闭套接字，因为套接字超时仅限制两次读取之间的空闲时间。每个退出路径均关闭套接字；
- 每次带截止时间限制的 DNS 查询在固定解析器 worker 池中运行，具有固定在途预算（`MAX_DNS_WORKERS` 个线程、`MAX_DNS_OUTSTANDING` 个运行及排队的查询）：等待者超时或取消时，查询保留预算槽位直至 `getaddrinfo` 真正返回，故不会提前释放预算或在池外积累；预算耗尽后以 `ResolverBusyError` 拒绝后续查询，而非启动额外线程或无限排队；
- 中止、超时或截断响应绝不作为文档返回：每条退出路径重新检查停止标志及截止时间（已关闭套接字可能读取为正常 EOF）；响应体短于声明的 `Content-Length` 时抛出 `TruncatedResponseError`，而非解析；
- 直接打开套接字，不读取代理环境变量或 netrc 凭据，TLS 保留默认验证上下文；
- 每个 URL 在进入错误结果、异常（包括链式原因）或日志行之前移除用户信息、查询字符串及片段。

## 限制

- 解析器从不响应的 DNS 查询无法被终止，因此获取在截止时间返回时查询仍在运行。
  它在上述固定解析池中运行，并持有预算槽位直到解析器真正返回；反复截止时间/取消超时填满池固定预算，而不是增加进程线程数。此时后续查询以 `ResolverBusyError` 拒绝，直至槽位释放。
  解析器能够响应的查询复用相同有界 worker（空闲池最多 `MAX_DNS_WORKERS` 个线程）。
- 调用取消仍不能撤销已发出的 I/O，但停止标志与绝对截止时间关闭套接字，使被放弃的 worker 在下一次阻塞套接字返回时结束（由 watchdog 轮询间隔限制），而非等待对端完成。
- 获取并发受插件自身槽位池约束，因此租户不能无限占用默认执行器。
- 测试针对本地 HTTP 服务器驱动真实获取路径（目标拒绝、重定向重新验证、DNS 固定、TLS 上下文、字节/解析上限、截止时间、取消、从不发送完整响应头的对端、槽位所有权用例及错误结果/日志脱敏）。
  它们还证明解析预算独立于等待者（超时查询不释放预算，预算耗尽时拒绝后续查询，仅查询真正结束后才恢复预算，且反复超时下池保持固定 worker/队列上限）。
  它们不获取公网内容。
