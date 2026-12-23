# Issue 3438 第 2B 轮：Webhook 准入与服务商故障

## Webhook 准入

此前统一 HTTP Bot 适配器在得知监听器能否接收消息前，就预留了一个键。
监听器队列已满时返回 503。容量恢复后重试产生 409，即使任何监听器都没有运行。
繁忙的同步会话也可能以同样方式消耗无关消息的键。

适配器现在在预留键前验证事件，并在会话繁忙或队列已满时释放预留。
两个容量回归用例均在继承的准入方法下失败（重试返回 409），而修复后通过（异步为 202，同步为 200）。

属性测试覆盖 Quart Webhook 分发器、公开机器人查询、签名验证、EBA 转换及监听器分发。
两个 Workspace 复用相同会话及键。有效交付的签名时间戳按递减顺序到达。
测试将监听器的 Workspace、机器人、launcher 及消息 ID 与每条回执核对。
门控同步监听器使首次交付保持未完成，同时重复事件及不同事件竞争相同会话。

HTTP Bot 使用两种独立检查。签名允许任一方向最多 300 秒（含）的时钟偏移。
可选幂等键防止在其保留窗口内重复交付。未带键但仍有效的签名不保证仅使用一次。
这些测试截至监听器分发及同步回复收集。Workspace 绑定存储及下游流水线不属于属性测试范围。

## 服务商故障

针对性聊天 429 和嵌入 503 的失败尝试携带已配置的 Retry-After 秒数。
与完整 SSE 流逐字节比较，覆盖 JSON 内部及 UTF-8 字符内部截断的情况。
HTTP 响应读取器抛出 IncompleteRead，并携带预期前缀，后续尝试成功。
该传输格式检查使用真实处理器和内存传输。TCP 测试需要允许回环套接字的 Linux 环境。

## 配额告警变异测试审核

基线提交 `1a35b3147e5fb64ccb889db3318390d5f658dba3`，Linux，CPython 3.14.10。
现有运行器生成了 `src/langbot/pkg/cloud/quota_warning.py` 的 74 个 AST 变异体。
抽样执行 13 个不同变异体，覆盖调度、领取及百分比渲染，每个变异体使用全新进程。其余 61 个未执行。

| 测试选集 | 执行 ID | 已杀死 | 存活 | 基线 / 总墙钟时间 |
| --- | --- | --- | --- | --- |
| 异步配额阈值与领取失败竞态 | M002, M003, M009, M010, M024, M026, M028 | 5 | 2 | 8.63 秒 / 44.25 秒 |
| 配额告警邮件渲染 | M019, M020, M021, M022, M038, M039 | 3 | 3 | 6.94 秒 / 28.16 秒 |

| 存活变异体 | 行为及测试边界 |
| --- | --- |
| M003 | 反转已结算缓存 50,000 条记录的裁剪条件。竞态测试使用小缓存检查交付，不观察负载下裁剪。 |
| M024 | 允许零上限通过第一个调度守卫。预留调用方仅针对正数上限调度告警。 |
| M019 | 在上限为零时求值百分比除法。渲染测试两次调用均提供正数上限。 |
| M021, M022 | 将非正数上限的兜底百分比改为 99 或 101。两个渲染示例都未进入该分支。 |

以下命令可在具有正常 asyncio 线程唤醒功能的 Linux 主机上复现选集。

```sh
.venv/bin/python -m tools.runners.mutation_audit \
  --target src/langbot/pkg/cloud/quota_warning.py \
  --test-cmd 'pytest -q tests/unit_tests/agent/test_async_state_machines_hypothesis.py -k "quota_race or failed_warning_claim"' \
  --only M002,M003,M009,M010,M024,M026,M028 --workers 3 --timeout 70

.venv/bin/python -m tools.runners.mutation_audit \
  --target src/langbot/pkg/cloud/quota_warning.py \
  --test-cmd 'pytest -q tests/integration/api/test_workspaces.py::test_daily_quota_warning_email_render' \
  --only M019,M020,M021,M022,M038,M039 --workers 2 --timeout 90
```

在本沙箱内，第一轮异步基线在 SQLite worker 空闲而事件循环等待 select 时，60 秒超时。
完成的审核采用 `pytest -p loop_tick`，使用临时 fixture 每 5 毫秒安排计时器唤醒选择器。
两个基线测试均使用真实 SQLite 通过。同一 fixture 用于每个异步变异体。渲染审核使用普通 pytest。

## 验证

检出版本使用可编辑的仓库内 `langbot-plugin` 0.7.33。
四个 Webhook 用例、三个现有 HTTP Bot 测试模块（租户隔离、Agent 边界及回复折叠）与两个内存模拟测试类，在选择器计时器支持下联合通过：**45 项通过，252 条警告，耗时 69.09 秒**。

使用普通 `.venv/bin/pytest -q` 运行两个完整请求测试文件，得到 **2 项失败、10 项通过、14 条警告、21 项错误，耗时 6.33 秒**。
全部 23 个未通过用例均在创建 TCP 套接字时由于 `PermissionError` 停止。新增回环截断测试属于这些未验证用例之一。
所有四个已修改 Python 文件通过 Ruff 检查及格式检查。模块依赖图门禁也通过。
