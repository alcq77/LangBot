# Issue #3438 第四阶段：HTTP 模糊测试、SQLite 偏斜负载及边界变异

候选版本：`b28156ec6f122322635f12532428f6475aff4166` 加第四阶段文件及用户控制器修复。
Linux、Python 3.14.10、pytest 9.0.3、Hypothesis 6.170.27；离线 `.venv`。
SDK：`langbot-plugin` 0.7.33，自检出版本的 `sdk/src/langbot_plugin` 导入。
未使用套接字、Provider 或远程服务。

## 结果

| 检查 | 结果 |
| --- | --- |
| 针对性 HTTP 和 SQLite pytest 运行 | **29 项通过，14 条警告，耗时 8.74 秒**（27 项 HTTP、2 项 SQLite） |
| 应用 xfail 前的初始化复现用例 | **3 项失败**，均返回 500 而非 400 |
| 已有重置密码、passkey 版本关卡及用户/MCP 边界测试 | **70 项通过，35 条警告，耗时 3.56 秒** |
| 全新 OSS Workspace 流程（使用真实 SQLite 创建账户并登录） | **1 项通过，72 条警告，耗时 22.37 秒** |
| 向量变异基线 | **21 项通过** |
| AST 变异审计 | **生成 5 个，执行 5 个，杀死 5 个，存活 0 个**，无超时/错误 |
| Ruff 检查及格式检查（三个新增 Python 文件） | 通过 |

修复所涉及的两个 Python 文件也通过 Ruff lint 和格式检查。

## HTTP 覆盖及限制

测试在 Quart 应用上挂载生产 User、Pipelines、Bots、KnowledgeBase、LLMModels 和 Workspaces 路由组，
使用生产 `BoundedJSONRequest`。通过 `app.test_client()` 覆盖路由装饰器、JSON 解码、
权限检查、错误映射和 Workspace ID 防护。
Hypothesis 对每个属性/端点运行 20 个有界、确定性示例，再加显式边缘用例。
客户端按事件循环缓存，避免每个示例都承担挂载开销；每个请求之前清空服务调用观测记录。

输入包括截断 JSON、非 UTF8 字节、非对象 JSON（包括 null）、错误 Content-Type、64 KiB 字符串、
生成的 Unicode/控制字符、任意授权值、格式错误的令牌、生成的 UUID 和编码的路径穿越路径。
额外属性覆盖错误的语言字段类型，以及通过资源路径尝试替换可信 Workspace ID。

断言要求干净的 4xx 响应、无受保护哨兵值、不含 traceback 或内部源码/堆栈路径，且不调用受保护服务。
全部五类资源的合法令牌详情请求为阳性对照：必须返回 200、暴露哨兵值并调用预期服务。
这可防止因路由缺失或始终拒绝的夹具导致隔离测试未实际验证便通过。

身份解析、成员发现和资源服务为显式小型替身，遵循已有控制器单元测试模式。
这是 HTTP 边界证据，**并非** JWT 加密验证、真实成员身份/RLS 验收，
也不是完整应用启动下的服务/模式模糊测试。被拒绝的 Workspace 选择器由目录替身拒绝；
独立的 Workspace 资源路径属性覆盖生产当前 Workspace 防护。

## 初始账户引导修复

在未初始化实例中，`POST /api/v1/user/init` 之前对 `{}`（缺少键）
和 `null` 或 `[]`（非法索引）返回 HTTP 500。
控制器现要求先提供具有非空字符串字段 `user` 和 `password` 的对象，再调用 `create_user`。
非法输入返回 HTTP 400，代码 `-1`、消息 `Invalid request parameters`。
服务保留电子邮件验证，控制器将其验证错误映射到同一响应。

移除严格 xfail 标记后，三个原始请求正文现均通过其干净 400 断言。

## SQLite 偏斜负载探针

真实 SQLAlchemy/aiosqlite 事务在启用生产写入排队的情况下，
通过 `write_slot` 和 `run_write_transaction` 对临时文件型数据库运行。
主探针使用四连接池，先后 16 和 64 个同时生产者，全部位于同一个 Workspace；
每 16 个中有 15 个针对热点会话。每个事务插入唯一回执并原子增加其计数器。

一个自有准入槽位暂停每批突发请求，直至全部生产者排队。
探针在此时检查等待者数量和零借出连接，并检查有界的活跃 asyncio 任务、
等待者排空及完成后无额外待处理任务。
它精确验证回执 ID 0 至 79 以及计数器 **hot=75、cold=5**。
未处理的锁/重试/超时错误使测试失败。
每次写入延迟必须低于八秒；四倍突发量必须在 `max(2 seconds,
12 * small-burst duration)` 内完成。这是宽松回归防护，不是吞吐量基准或渐近复杂度声明。

独立的 32 等待者取消突发必须排空准入并允许下一次真实事务完成。
未观测到丢失写入、未处理锁错误或协程泄漏。多引擎/进程争用和 PostgreSQL 未测试。

## 定向变异审计

原始第四阶段脚本遍历 AST 节点，每次生成一个变更：
比较边界（`==`/`!=`、`<`/`<=`、`>`/`>=` 和成员关系）、`and`/`or`、
移除 `not` 以及布尔常量。每个候选在可丢弃的符号链接覆盖层运行，
PYTHONPATH 上具有私有目标模块。从不改写原始目标。
基线失败则中止；pytest 失败、存活变异体、工具错误和超时分别报告。
日志、JSON、耗时及差异保留于所请求的输出目录。命令使用 argv 而非 shell。

此目标没有相等/顺序比较、`and` 或布尔常量可变异；
五个可用位置均执行一次，每次使用独立 pytest 进程。
基线与变异体子进程的总时间约 16 秒。
该操作符集合中未发现因断言薄弱而存活的变异体。

| ID | 原始行 | 变异 | 结果 / 证据 |
| --- | --- | --- | --- |
| M001 | 33 | `if not raw` → `if raw` | 杀死：None 处理及非空过滤器断言 |
| M002 | 35 | 从 dict 类型防护移除 `not` | 杀死：合法隐式/显式过滤器抛出异常 |
| M003 | 67 | `field_aliases or {}` → `field_aliases and {}` | 杀死：别名映射及 None 别名用例 |
| M004 | 71 | `resolved in supported_fields` → `not in` | 杀死：保留/丢弃字段断言 |
| M005 | 42 | `op not in SUPPORTED_OPS` → `in` | 杀死：支持/不支持的操作符测试 |

这是有界变异审计，不证明所有高风险边界变异或所有向量行为均已覆盖。
已有向量测试套件无需更改。

新审计请使用仓库的[变异运行器](../../tools/runners/mutation_audit.py)。
它写入 `mutation-report.json` 和 `mutation-report.md`。
上表记录原始第四阶段运行。

## 复现与沙箱适配

未适配的所请求 pytest 命令在该受限环境中停滞。
独立的延迟 `asyncio.to_thread` 操作也在循环完成/关闭期间停滞；
限制 selector 阻塞解决了该复现及实际 HTTP/SQLite 测试。
线程到事件循环的套接字唤醒是疑似沙箱交互问题，并非已确认 LangBot 缺陷。

仅为验证，`/tmp/issue-3438-phase4-env/sitecustomize.py` 包含：

```python
import selectors

class PollingSelector(selectors.DefaultSelector):
    def select(self, timeout=None):
        return super().select(0.001 if timeout is None else min(timeout, 0.001))

selectors.DefaultSelector = PollingSelector
```

此适配器改变事件循环轮询，而非请求处理、数据库驱动、生产准入或断言。
它位于检出版本之外。通过结果以该适配器为条件；此处未经适配的执行不能算通过。
具有正常线程唤醒的普通 Linux 环境应无需该适配器即可运行。

```bash
PYTHONPATH=/tmp/issue-3438-phase4-env .venv/bin/pytest tests/unit_tests/api/test_api_contract_fuzz_hypothesis.py tests/unit_tests/persistence/test_skewed_load_guard.py -q
PYTHONPATH=/tmp/issue-3438-phase4-env .venv/bin/pytest tests/unit_tests/api/test_user_reset_password.py tests/unit_tests/api/test_passkey_edition_gate.py tests/unit_tests/api/test_user_mcp_boundaries.py -q
PYTHONPATH=/tmp/issue-3438-phase4-env .venv/bin/pytest tests/integration/api/test_fresh_oss_workspace_journey.py -q
.venv/bin/python -m tools.runners.mutation_audit --target src/langbot/pkg/vector/filter_utils.py --test-cmd '.venv/bin/pytest tests/unit_tests/vector/test_filter_utils.py -q' --output /tmp/issue-3438-phase4-mutation
.venv/bin/ruff check src/langbot/pkg/api/http/controller/groups/user.py tests/unit_tests/api/test_api_contract_fuzz_hypothesis.py tests/unit_tests/persistence/test_skewed_load_guard.py
.venv/bin/ruff format --check src/langbot/pkg/api/http/controller/groups/user.py tests/unit_tests/api/test_api_contract_fuzz_hypothesis.py tests/unit_tests/persistence/test_skewed_load_guard.py
```

本地证据：`/tmp/issue-3438-phase4-pytest.log` 和
`/tmp/issue-3438-phase4-mutation/{report.json,baseline.log,M00*.log,M00*.diff}`。
审计使用标准 selector，无需适配器。
未运行完整 Core、Runtime/插件传输、数据库多租户及外部后端；
不声称这些边界已达到合并就绪。
