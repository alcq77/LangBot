# Issue 3438 第 7A 轮：SDK 运行时状态机

13 个回归用例验证 Plugin Runtime RPC 读取器及 Box 会话管理器。
测试使用三个固定种子（7、43、3438）、asyncio 事件及现有 SDK fixture。独立 SDK 声明 pytest 与 pytest-asyncio。两个新增模块无须 Hypothesis 插件即可运行。

## 发现与修复

| 边界 | 故障 | 回归检查 |
| --- | --- | --- |
| RPC 请求准入 | 读取器在检查类型前就将解码值用于分发及任务索引。使用仍活跃序列号的第二个入站请求可重复运行操作，并替换原始取消目标。 | 在读取器验证整数序列及字符串操作。保留原始任务，直至完成。出站调用可独立使用相同编号。心跳授权测试现在在业务通道饱和时为 ping 分配不同 ID。 |
| 对端取消 | 在无信封上下文的操作上注册取消回调时，将不存在的取消当作带 `None` 上下文的待处理取消。 | 操作到达等待点，且只有对端请求取消后才触发回调。 |
| 重连 | 暂停在流 yield 处的消费者在断连后保留路由条目。恢复时可能通过替换连接发送旧流的确认或取消。 | 断连时分离旧响应路由。暂停于确认边界的消费者观察到断连，替换连接收到零个清理帧，新调用取得自己的响应。 |
| Box Workspace 容量 | 后端关闭失败后恢复已隔离的会话，却释放其 Workspace 槽位。第一个后端仍拥有其 Workspace 时，另一会话可占用该槽位。 | 在清理失败及重试等待者被取消时保留预留。待后端停止且目录删除成功后再复用。 |

## 状态与文件系统检查

RPC 模型启动 12 个出站调用，保持一个入站操作挂起，按打乱顺序完成、失败或取消各调用。每次转换后比较待处理序列集合。
畸形 JSON、缺失字段、未知 ID 及迟到的重复响应与有效流量交错。断连检查覆盖待处理的单次调用、一个已索引的流，以及启用关闭时取消的正在执行的入站操作。

Box 模型每个种子运行 40 次转换，三个逻辑会话竞争两个槽位。将实际模型与会话注册表、预留、拥有的目录、后端启动/停止平衡及每个活跃会话中同一 outbox 路径的内容比较。
独立竞态在一个会话上排队第二次执行，同时另一个会话完成。
取消及后端超时使第一个会话退役，并隔离其排队调用者。普通后端异常允许复用及后续显式删除。

文件检查使用真实临时目录。重新创建的会话拒绝旧代次，导出的目录只包含选定运行的文件，无效路径及符号链接读取失败，同时相邻哨兵文件在删除后保留。
新增用例使用 SDK 模拟执行后端及其继承的 Workspace 文件操作。超时用例注入后端的超时结果。

## 验证

Linux、Python 3.14.10、pytest 9.0.3、可编辑仓库内 SDK 0.7.33。
候选版本为基于 `666d2631e3431d190508ca719afbee6d9a542c54` 的工作树。
此沙箱拒绝 asyncio 本地套接字对发送，直接异步运行停滞。完成的运行使用现有临时选择器适配器，将轮询间隔限制为 1 毫秒。

从仓库根目录执行，本沙箱需导出 `PYTHONPATH=/tmp/issue-3438-phase4-env`：

```sh
.venv/bin/pytest sdk/tests/test_runtime_io_state_machine.py sdk/tests/box/test_box_runtime_state_machine.py
.venv/bin/pytest -q sdk/tests/runtime/io/test_handler.py sdk/tests/runtime/io/test_stream_flow_control.py sdk/tests/runtime/io/test_heartbeat_admission.py sdk/tests/runtime/io/handlers sdk/tests/box/test_admission.py sdk/tests/box/test_runtime.py sdk/tests/box/test_network_workspace.py sdk/tests/box/test_directory_archive.py
.venv/bin/pytest tests/integration/plugin --required-suite sdk_core -q -rs
.venv/bin/pytest -q plugins/misc/HelloPlugin/tests/test_shared_runtime.py
.venv/bin/pytest -q plugins/Runner/LocalAgent/tests/test_sdk_runtime.py plugins/Runner/LocalAgent/tests/test_stream_consumption.py
(cd sdk && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$OLDPWD/.venv/bin/pytest" -p pytest_asyncio.plugin -p anyio.pytest_plugin -q tests/test_runtime_io_state_machine.py tests/box/test_box_runtime_state_machine.py)
```

| 运行 | 结果 |
| --- | --- |
| 两个新增模块 | 13 项通过，1 条警告，耗时 1.80 秒 |
| 现有 SDK IO 及 Box 选集 | 525 项通过，9 条警告，耗时 58.68 秒 |
| Core 必需 SDK 契约 | 59 项通过、14 项未选中、134 条警告，耗时 15.82 秒 |
| HelloPlugin 共享运行时使用方 | 3 项通过，7 条警告，耗时 0.65 秒 |
| LocalAgent SDK 运行时及流消费 | 2 项通过、10 条警告、21 项初始化错误，耗时 4.17 秒。WebSocket 服务器无法绑定回环地址。 |
| 从 SDK 目录仅加载 asyncio 和 AnyIO 插件运行两个模块 | 13 项通过，1 条警告，耗时 1.71 秒 |
| Ruff 检查及格式检查 | 全部五个涉及的 Python 文件通过 |

SDK 解释器矩阵、已发布 SDK 兼容性、真实 Docker/nsjail/E2B 及完整 HTTP-to-Runner-to-Box 文件交付仍未验证。
