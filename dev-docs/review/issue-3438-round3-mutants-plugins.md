# Issue 3438 第 3B 轮：配额告警、插件升级与 SQLite 回收

第 2B 轮存活的五个配额告警变异体均被杀死两次。
插件测试暴露一项市场故障隔离缺陷：畸形记录可能使运维人员列表中的所有后续插件无法接受检查。

## 配额告警

审核使用未修改的生产模块及三个新测试。生成 74 个变异体，选取第 2B 轮五个存活变异体，各自在两个独立 pytest 进程中运行。
原模块通过全部三个测试。运行器报告 `KILLED=5`，基线耗时 9.60 秒，总墙钟时间为 32.31 秒。

| ID | 变异体观察到的故障 |
| --- | --- |
| M003 | UTC 日期变化后，结算一个 Workspace 时缓存留有 50,000 条过期记录。测试还检查现有当天记录经过裁剪后仍保留。 |
| M019 | 渲染零上限时抛出 `ZeroDivisionError`。 |
| M021 | 零上限的标题显示 99%。 |
| M022 | 零上限的标题显示 101%。 |
| M024 | used=1、limit=0 时调度触发了一次后台告警。 |

零上限用例直接验证渲染器及调度器。当前预留路径只在上限为正数时调用调度器。M003 测试预置可达的进程缓存状态，以在单次调用中验证日期切换。

```sh
.venv/bin/python -m tools.runners.mutation_audit \
  --target src/langbot/pkg/cloud/quota_warning.py \
  --test-cmd 'pytest -q tests/unit_tests/cloud/test_quota_warning_boundaries.py' \
  --only M003,M019,M021,M022,M024 --workers 2 --repeat 2 --timeout 90 \
  --output /tmp/3438-round3b-audit
```

## 插件打包与升级

- 生成的文件名及二进制载荷通过 SDK 打包器在嵌套 ZIP 内往返。软件包只包含选中的插件目录。另一用例验证旧版 CP437 文件名的往返。
- 路径遍历项及符号链接项在解包前失败。其他用例覆盖空白 ZIP、截断 ZIP、缺失 manifest 及单个成员超过 128 MiB 预算。大小测试提供超大目录元数据，而不分配大型载荷。
- 运维扫描测试并发保持两个 Workspace 升级活跃，检查其 Workspace 上下文及并发上限，并在六个安装之一注入持续故障。五个升级完成。下一轮扫描修复第六个，第三轮扫描零升级调用。
- 两个回归输入复现市场缺陷。包含 `plugin: null` 的 JSON 响应抛出 `AttributeError`，无效响应编码抛出 `UnicodeDecodeError`。元数据读取器现在跳过每个畸形响应，并返回下一个插件的兼容版本。

## SQLite

生成的数据库改变页大小、废弃记录及初始空闲列表大小。
检查覆盖空闲列表为空、完全回收、第二轮空闲、截断 WAL 检查点后的物理大小以及重新打开后准确的保留行。
维护期间独立连接分别保持读者快照及未提交写者。写者提交后回收结束，读者在开始新事务时看到更新。

首批 vacuum 提交后注入错误，留下部分回收的数据库。单连接池的下一借用者看到原 busy timeout。后续一轮清空空闲列表、保留指定行并通过 SQLite 完整性检查。

## 验证范围

Linux、CPython 3.14.10、SQLite 3.54.1、可编辑的仓库内 SDK 0.7.33，工作树基于 `a222577f93bcbdeb73829298eb256faa603f9157`。
归档成功用例运行真实 SDK 打包子进程。市场测试使用进程内 HTTP 传输及有状态连接器替身。
SQLite 测试使用本地文件及独立数据库连接。未重新测量生产 E2E 覆盖百分比。

合并运行 **39 项测试通过、14 条警告，耗时 19.54 秒**。
之前两轮使用每测试唤醒计时器的运行在 SQLite 集成测试拆除阶段停滞，已中断。
由于本沙箱拒绝套接字对唤醒，完成的运行在整个 pytest 进程中将选择器等待限制为 1 毫秒。全部三个新模块和两个现有回归模块都在此进程运行。

```sh
PYTHONPATH=/tmp/3438-r3b-pytest timeout 160 .venv/bin/pytest -p selector_tick \
  -o faulthandler_timeout=35 -q \
  tests/unit_tests/cloud/test_quota_warning_boundaries.py \
  tests/unit_tests/plugin/test_github_archive_and_upgrade_hypothesis.py \
  tests/unit_tests/plugin/test_marketplace_upgrade.py \
  tests/unit_tests/persistence/test_sqlite_reclamation_hypothesis.py \
  tests/integration/persistence/test_sqlite_reclamation.py
```

在 asyncio 唤醒正常的 Linux 主机上，通过 `.venv/bin/pytest -q` 运行同样的五个文件。全部四个已修改 Python 文件均通过 `.venv/bin/ruff check` 和
`.venv/bin/ruff format --check`。模块依赖图门禁也在项目解释器下通过。
