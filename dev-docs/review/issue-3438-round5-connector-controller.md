# Issue 3438 第 5B 轮：连接器与流水线并发

原实现中复现两项竞态。两者都涉及工作生命周期超出其所有者。

| 边界 | 复现及观察到的故障 | 修复 |
| --- | --- | --- |
| Core Plugin Runtime 处理器 | 读取器分发入站操作后，该操作挂起。关闭对端时，读取器可以退出，操作却仍在等待。 | 启用仓库内 SDK 处理器的连接级操作取消机制。断开连接现在会在读取器返回前取消并等待已接收操作结束。 |
| 消息聚合器 | 两个会话都有待触发的防抖计时器。在第一次入队期间取消排空操作，第二个缓冲区留在映射中，但计时器已结束。该会话需要再次收到消息或显式刷新才能交付消息。 | 领取各批次时取消其计时器。排空操作会快照缓冲区标识，因此等待另一个会话时，计时器可以交付某批次。排空操作等待该计时器结束，同一键下的替换批次保留自身的防抖时长。 |

## 测试覆盖内容

- **连接器。** 两至四个传输代次通过内存 JSON 帧使用真实 Core 握手、重连循环和 SDK 操作读取器。每轮握手后有三个调用者等待，同时重复重连请求竞争同一恢复任务。Hypothesis 改变回复顺序及断连时仍在途的调用。每个响应携带其调用者的令牌与代次。测试注入过期、重复和未知 ID，并在替换处理器上的 ID 仍活跃时，向已退役的处理器交付迟到响应。检查调用者结果、空等待者映射、每代一次断连通知，以及关闭后的事件循环任务集。另一个入站操作测试为操作体设置门控，并检查读取器结束时该操作已退出。
- **Controller 与 QueryPool。** 生成的调度序列将三个会话的工作填入真实池。门控流水线记录每次进入，同时测试选择一个活跃 worker 完成、取消或失败。根据各会话未完成工作及两个配置上限计算预期占用。测试比较全部启动 ID 和已准入 ID，并在排空后检查信号量容量、池索引及任务。将流水线执行、Workspace 绑定验证与引导隔离，使测试能控制 worker 生命周期。
- **MessageAggregator。** 生成的突发消息覆盖计时器替换、达到批次上限的强制刷新及部分批次排空。每个会话的输入台账预测确切批次内容与顺序。两个受控过期调度覆盖排空取消及排空等待期间计时器交付的情况，包括同一键下新批次到达。

这些均为进程内测试。连接器测试使用仓库内 SDK，并以内联方式执行 JSON 编解码。真实 Runtime 子进程、网络传输和真实插件负载不在本次运行范围。

## 验证

Linux 工作树基于 `db3bd0d35609157c738ca3aab87748dc23322a5f`，Python 3.14.10、仓库内 `sdk/src/langbot_plugin` 0.7.33、Hypothesis 6.170.27。针对性测试直接运行。沙箱拒绝在 asyncio 的本地套接字对上发送数据，使一个等待线程完成的现有测试停滞。更广泛的运行从 `/tmp` 加载临时 pytest 插件，将选择器等待限制为 1 毫秒。在这一调整下应用、测试预期及异步 worker 线程正常运行。

```bash
.venv/bin/pytest -q tests/unit_tests/plugin/test_connector_lifecycle_hypothesis.py \
    tests/unit_tests/pipeline/test_controller_aggregator_hypothesis.py
PYTHONPATH=/tmp .venv/bin/pytest -p r5_asyncio_poll -q \
    tests/unit_tests/plugin/test_connector_*.py tests/unit_tests/pipeline/
PYTHONPATH=/tmp .venv/bin/pytest -p r5_asyncio_poll -q tests/unit_tests/plugin/test_handler*.py

files=(src/langbot/pkg/{pipeline/aggregator,plugin/handler}.py
       tests/unit_tests/{plugin/test_connector_lifecycle_hypothesis,pipeline/test_controller_aggregator_hypothesis}.py)
.venv/bin/ruff check "${files[@]}"
.venv/bin/ruff format --check "${files[@]}"
```

| 检查 | 结果 |
| --- | --- |
| 新模块 | 6 项通过，14 条警告，耗时 1.85 秒 |
| 连接器通配测试和完整流水线单元测试集（含新测试） | 1201 项通过，147 条警告，耗时 61.57 秒（0:01:01） |
| 处理器单元测试 | 192 项通过，19 条警告，耗时 5.33 秒 |
| Ruff lint 与格式 | 全部四个 Python 文件均通过两项检查 |
