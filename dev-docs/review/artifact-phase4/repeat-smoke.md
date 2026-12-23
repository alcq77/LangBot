# 开发环境 SQLite 重复冒烟测试

于 2026-11-17 在新的 Linux 开发环境执行，使用 Python 3.12 及当前检出目录的可编辑模式 SDK。
开始时间：`2026-11-17T06:51:00.739347+00:00`。

**结果：8 轮、24 次用例执行通过、0 跳过、0 失败。**
测试框架退出码为 0。请求执行 60 秒，间隔为 1 秒；最后完整一轮约在 64.3 秒时结束。
达到截止时间后不启动新一轮，但不会截断正常进行中的轮次。

本次针对基于 `83b6b0607b426db3a35f8dbe22e556dfe96d0938`、
**含未提交修改的开发检出目录**运行。变更尚在整合。
这并非最终不可变候选 SHA 的证据；提交后需重新运行。
本次为真实 SQLite 上反复启动全新 pytest 进程的测试，并不证明长时间 Core、PostgreSQL/S3、
Runtime、模型理解或一小时耐久测试通过。

采用当前运行器路径的命令：

```sh
.venv/bin/python -m tools.runners.skill_artifact_soak \
  --duration 60 --interval 1 --output .qa/phase4-repeat-smoke \
  'tests/integration/storage/test_skill_artifacts.py::test_skill_artifact_fixed_version_no_copies_and_restart[sqlite-database]' \
  'tests/integration/storage/test_skill_artifacts.py::test_skill_artifact_gc_never_deletes_package_or_other_reference[sqlite-database]' \
  'tests/integration/storage/test_skill_artifacts.py::test_skill_artifact_read_lease_cancel_releases_pin[sqlite-database]'
```

| 轮次 | 含 pytest 启动时间的实际秒数 | 测试数 | 结果 |
| --- | ---: | ---: | --- |
| 1 | 8.562 | 3 | 通过 |
| 2 | 6.947 | 3 | 通过 |
| 3 | 6.556 | 3 | 通过 |
| 4 | 8.149 | 3 | 通过 |
| 5 | 6.454 | 3 | 通过 |
| 6 | 6.648 | 3 | 通过 |
| 7 | 6.643 | 3 | 通过 |
| 8 | 7.353 | 3 | 通过 |

各轮原始日志/XML 及 `rounds.ndjson` 生成于命令的输出目录。
随审查交付提供脱敏文件；仅提供此工作区的相对位置，不构成接收者可以访问的证据链接。

测试框架检查：`python -m unittest tools.tests.test_skill_artifact_soak -v` 通过 3 项测试。
Ruff 检查/格式化及文档差异空白检查已通过。
MCP 技能 `lbs index` 与 `lbs validate` 成功完成。
公开文档已更新英文、中文和日文版；本任务未执行完整站点构建。
