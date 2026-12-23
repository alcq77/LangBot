# 共享运行时源码候选（SDK >=0.7.4）

本源码声明 `shared-runtime-v1` 和 `stateless-v1`。尚未获得认证，也不宣称已通过真实供应商服务的验收。认证还需要独立审查、签名人批准以及两个 Workspace 的调用验收。

- `initialize()` 为进程级操作，不接触任何配置。
- Tavily API 密钥通过**当前调用**中的 `self.get_plugin_config()`（任务本地的安装实例快照）读取。任何时候都不会复制到实例字段或模块全局变量。
- 每次调用使用该密钥构建 `TavilyClient`。
- `TavilyClient.search` 是同步方法；通过 `asyncio.to_thread(...)` 调度，避免较慢的供应商调用阻塞共享事件循环，以及工作进程中的其他所有租户。
- 不存在以绑定为键的缓存或脱离调用的任务，因此 `on_installation_revoked()` 无需释放任何资源。

<a id="limits"></a>

## 限制

- 将任务交给线程执行意味着调用被取消时，无法保证已经发出的供应商搜索请求被回滚；请求会在工作线程中执行完毕。
- 并发量受默认执行器线程池限制。
- 测试通过进程内的替身对象替代 `TavilyClient`；并非付费或真实的 Tavily API 测试。
