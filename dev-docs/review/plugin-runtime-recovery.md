## 运行时恢复与载荷限制

Workspace 分发在同步安装状态前，等待活跃的 Plugin Runtime 重连。
等待上限为 30 秒；若配置的连接超时时间更短，则以其为准。超时返回显式重试提示，但不取消共享恢复。取消单个请求也不会停止恢复。已分发的操作不会重试。

### 重连

Core v4.11.5 与 master 的 `0d3aa694c` 具有相同连接器实现。`_prepare_workspace_context` 只检查处理器是否存在，并在断连回调替换处理器期间立即拒绝请求。握手期间正在构造的处理器也尚未就绪，不能用于分发。现有重连循环恢复传输，但入站请求并不会等待它。

修复使用受管理传输的就绪检查，并通过 `asyncio.shield` 等待已有重连任务。Workspace 验证仍先于等待；就绪后同步安装。已禁用插件不等待。连接器断开且无活跃恢复时仍然显式失败。

### 操作超时

操作超时并不证明存在死锁。
使用 SDK 0.7.23 的操作处理器进行真实回环 WebSocket 探测，在模拟首个模型数据块延迟 16 秒的情况下，约 15 秒后抛出 `Action invoke_llm_stream call timed out`。
并发 ping 及超时后的 ping 均成功。公开流式代理使用处理器默认的 15 秒空闲截止时间，而运行时中继使用 120 秒。事件分发及旧版工具调用使用 180 秒截止时间。

已包含在 0.7.23 中的 SDK 提交 `525d49be`（PR #129）保留传输控制执行器容量。已包含在 4.11.5 中的 Core 提交 `5ef31d965`（PR #2924）处理 Host 执行租约。
现有容量、超时、响应路由及事件循环监控测试通过。本次不包含额外超时或执行器变更。

### 载荷限制

12 MiB 内联 base64 图片在添加操作信封前变为 16 MiB。构造的事件占用 16,778,331 字节，超过 16,777,216 字节的传输预算。
流式响应单独具有 1,048,576 字节的帧预算，并非 16 MiB 限制的另一实例。

SDK 保留两种限制。WebSocket 与 stdio 出站错误报告实际大小、预算，并指引缩小附件或使用引用而非内联 base64。
流式错误报告自身预算，并建议使用更小数据块或附件引用。拒绝后连接仍可处理下一条消息。第三方插件载荷语义保持不变。

### 验证

`tests/manual/plugin_runtime_reconnect.py` 将生产 Core 连接器与隔离的 Docker Plugin Runtime 配合测试。
两个进程可在隔离网络上的独立 Python 3.12 Docker 容器内运行。它仅停止并启动指定测试运行时，在恢复期间分发消息，发送超大图片事件，然后再分发一条正常消息。设置 `SPACE__DISABLE_TELEMETRY=true`，并使用独立运行时数据及仅供测试的控制令牌。

| 场景 | v4.11.5 / SDK 0.7.23 | 修补后的 Core / SDK |
| --- | --- | --- |
| 运行时重启期间分发 | 立即出现 `PluginRuntimeNotConnectedError` | 等待重连并成功分发 |
| 12 MiB 内联图片 | 通用 16 MiB 限制错误 | 限制、实际大小及可执行指引 |
| 超大事件后的正常消息 | 已交付 | 已交付 |
| 本次重启实验中运行时 OOM 状态 | false | false |

运行针对性回归测试集：

```sh
uv run --no-sync pytest tests/unit_tests/plugin -q
# In langbot-plugin-sdk:
uv run --no-sync pytest tests/runtime/io tests/runtime/test_bounded_executor.py tests/runtime/test_event_loop_monitor.py -q
```

两个 Python wheel 均成功构建。两个包版本均未改变。

### 限制

Docker 测试工具提供空的 Workspace 安装清单；传输、握手、事件 RPC 和重连是真实的，但并非完整机器人平台/UI 或已安装插件的端到端测试。
慢模型探测使用受控延迟，而不是真实生产模型账户。

仅凭生产故障特征，无法将每次断连归因于容器重启、OOM、网络中断或心跳饥饿，也无法将各次超时归因于模型延迟还是阻塞插件代码。
关联这些情况需要受影响运行时的日志、容器退出/OOM 状态及运行时指标。不根据汇总遥测数量推断环境原因。Windows 进程输出行为由 LANG-390 单独覆盖。
