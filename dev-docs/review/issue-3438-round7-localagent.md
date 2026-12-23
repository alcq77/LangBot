# Issue 3438 第 7B 轮：LocalAgent 生命周期测试

21 个新增用例在工具循环中发现两项缺陷。两项回归使用 Linux 上的仓库内 SDK 均通过。完整 SDK 运行时及依赖准入检查仍需在 CI 中执行。

## 修复

- 达到工具迭代上限时，循环将每个规范化 `ToolCallRequest` 再次交给原始服务商解码器。解码器生成了新 ID，使被跳过的工具结果不再匹配助手的请求。上限路径现在直接使用规范化的请求 ID。批次测试按原始请求顺序比较每个结果 ID 及内容，包括重复 ID。
- 含孤立代理码位的长字符串结果进入严格 UTF-8 字节计数，将一次成功调用变成工具错误。短字符串也可能将相同无效字符带入 SDK 序列化。执行器在构建预览前，将面向模型的字符串结果及完成事件中的代理码位替换为 U+FFFD。有效 Unicode 和空字符串保留原内容。

## 用例覆盖

| 边界 | 输入及观察结果 |
| --- | --- |
| 工具批次 | 两个有种子的批次序列覆盖串行与并行及两种模型模式。每个序列混合畸形 JSON、非对象 JSON、未知名称、重复 ID，以及空字符串、Unicode、代理码位及 64 KiB 输出。测试按 ID 和名称跟踪未完成执行，将 Host 分发与已授权有效调用比较，并检查按源顺序排列的历史记录。仅调用工具的模型在批次上限为 N 时运行 N+1 次，最后一个批次没有分发。LocalAgent 没有独立的模型轮数上限。 |
| 服务商流 | 三个种子将两次调用的 JSON 参数拆分并交错分布在多个块中。下一轮模型必须收到两个重组后的工具结果。EOF 与可见部分数据块后的服务商异常均产生一次失败、关闭服务商并丢弃待处理调用。 |
| 运行控制 | 事件保持一个活跃服务商或两个并行工具处于未完成状态，随后测试改变 Host 取消状态或缩短 Host 截止时间。每次运行必须产生指定的终止失败、关闭每个已启动操作，且不再发起模型调用。 |
| 引导 | 工具阻塞期间和最终引导拉取阻塞期间分别收到输入。三次模型输入准确展示每条消息何时可见，且没有任何消息被重复追加。 |
| Box 暂存 | 排队的沙箱工具在附件导入被取消后恢复。成功重试设置沙箱路径。过期来源保留原文件内容并显示导入诊断。两种情况均使插件临时目录为空。Host 导入是测试数据，因此真实 Box 后端的物理清理不属于本次检查。 |
| Token 回退 | Host 返回负计数时触发估算。四十组有种子的文本历史覆盖空输入、孤立工具消息、控制字符、孤立代理码位及异常服务商元数据。估算覆盖文本长度，重复执行结果完全相同，且仅需调用 Host 一次。 |

## 复现与结果

测试工作树基于 `666d2631e3431d190508ca719afbee6d9a542c54`。Core 使用 Python 3.14.10、可编辑 `sdk/src`（`langbot-plugin 0.7.33`）、pytest 9.0.3 及 pytest-asyncio 1.3.0。LocalAgent 声明 pytest、pytest-asyncio 与 Ruff 为开发依赖。新模块使用标准库生成输入和同步。

从 `plugins/Runner/LocalAgent/` 执行，设置 `export PYTHONPATH="$PWD"` 和 `bin="$(git rev-parse --show-toplevel)/.venv/bin"`。

| 命令 | 观察结果 |
| --- | --- |
| `"$bin/pytest" -q tests/test_localagent_state_machine_and_fuzz.py --tb=short` | 21 项通过，7 条警告，耗时 2.85 秒 |
| `"$bin/pytest" -q --ignore=tests/test_sdk_runtime.py --ignore=tests/test_shared_release.py --ignore=tests/test_shared_runtime.py` | 393 项通过，7 条警告，耗时 7.78 秒 |
| `"$bin/pytest" -q --ignore=tests/test_shared_release.py --tb=line` | 395 项通过、10 条警告、38 项错误，耗时 9.36 秒。全部 38 项错误均出现在测试数据初始化阶段，原因是沙箱拒绝回环绑定。 |
| `"$bin/pytest" -q` | 在 SDK 依赖准入期间中断。单独重跑 `tests/test_shared_release.py` 也超过 25 秒进程超时。 |
| `"$bin/ruff" check .` 和 `"$bin/ruff" format --check .` | 插件全范围两项检查均通过，39 个文件已经符合格式。 |

单独执行的 `uv sync --locked --extra dev` 无法访问 PyPI 安装锁定 SDK（0.7.23）。已发布 SDK 的兼容性在此处尚未验证。
