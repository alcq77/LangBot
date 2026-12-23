# Issue 3438 第 6B 轮：MCP 契约与任务关闭

## 发现

原检出版本有两项生命周期回归失败。

- 在 Workspace 任务第一次事件循环轮转前取消它，会取消外层任务并将传入协程留在 `CORO_CREATED` 状态。共享的分离任务辅助函数现在在取消过程中负责管理传入协程，包括事务提交门控导致延迟执行的情况。回归测试检查排空后的协程状态。
- `AsyncTaskManager.wait_all()` 仅获取一次快照。用户任务在等待开始后加入时，等待可能在该任务仍释放资源时结束。管理器现在每处理一批后检查是否仍有待处理任务。回归测试将迟到任务保持在取消处理器内，并检查释放它后等待结束。

## 覆盖的契约

MCP 属性测试向真实无状态 `/mcp` ASGI 挂载点在进程内发出 POST。每个样例获取全新 SQLite 数据库，包含两个 Workspace 的流水线记录及已哈希的有效密钥和撤销密钥。
测试使用生产密钥服务、ApplicationAPI 授权、租户范围及流水线 SQL。测试数据提供执行绑定，并对机器人绑定和运行时移除钩子使用桩代码。
SQLite 覆盖应用层 Workspace 谓词。PostgreSQL RLS 和网络部署不在本轮范围。

畸形 JSON、无效 RPC 信封、未知工具名、错误参数类型以及过长制品 ID 必须产生协议或工具错误。标识符输入包括生成的 UUID、任意 Unicode、nil UUID 及包含 NUL 和换行字符的字符串。
每个响应均检查服务器错误及 Python traceback 泄露。读者可获取自身流水线，写者可删除自己的流水线；写者读取或删除相邻流水线时收到“Resource not found”。凭据缺失和已撤销的情况均收到 HTTP 401。这些用例不需要改动 MCP 实现。

任务状态机每次推进私有事件循环一轮。它跨两个实例、两个 Workspace 和两个部署代次生成用户及系统 worker。Future 驱动成功或失败，清理最多额外耗费三轮。
模型按预期所有者检查按 ID 取消及通过 Workspace/代次过滤查询后取消。每一步后比较实际存活事件循环任务与管理器追踪状态。
应用范围取消及有界排空后，检查每个协程均已关闭、不再有存活任务，并遵循配置的两条完成记录历史上限。排空操作假定取消为协作式。

## 验证

Linux 检出版本 `24af1639ba41597bd99bbe7de46d50df1e118302` 包含上游 `5e9ecf7fd7` 的导入。
本地编辑使用 Python 3.14.10、Hypothesis 6.170.27 和可编辑仓库内 `langbot-plugin` 0.7.33 测试。

沙箱拒绝向 asyncio 唤醒套接字对写入。独立 aiosqlite 连接在默认选择器下停滞。此处通过临时 pytest 插件将每次 epoll 等待限制在 5 毫秒，使 SQLite worker 可以完成。在不受限制的 Linux 主机上，直接使用下列命令。本沙箱中 pytest 还使用 `PYTHONPATH=/tmp` 和 `-p r6b_loop_poll`。

```bash
.venv/bin/pytest -q tests/unit_tests/core/{test_taskmgr,test_taskmgr_state_machine_hypothesis,test_app_shutdown}.py \
  $(rg --files tests/unit_tests/api | rg '/test_[^/]*mcp[^/]*\.py$' | sort)
.venv/bin/pytest -q tests/unit_tests/persistence/test_tenant_uow.py -k 'detached or after_commit'
.venv/bin/pytest -q $(rg --files tests/unit_tests/{provider,schedule} | rg '/test_[^/]*mcp[^/]*\.py$' | sort)
files=(src/langbot/pkg/core/{task_boundary,taskmgr}.py
       tests/unit_tests/{api/test_mcp_contract_fuzz_hypothesis,core/test_taskmgr_state_machine_hypothesis}.py)
.venv/bin/ruff check "${files[@]}"
.venv/bin/ruff format --check "${files[@]}"
.venv/bin/python scripts/gates/check_module_graph.py
```

- MCP API 与核心生命周期测试选集报告 166 项通过，417 条警告，耗时 41.47 秒。
- 持久化选集报告 6 项通过、125 项未选中、24 条警告，耗时 4.58 秒。
- 额外的服务商和调度选集报告 24 项失败、120 项通过、14 条警告，耗时 4.08 秒。全部 24 项失败均发生在外部 MCP 客户端测试绑定 127.0.0.1 本地 TCP 监听器时。其真实网络行为在本沙箱内尚未验证。
- Ruff lint、四个文件的格式检查及模块依赖图门禁通过。
