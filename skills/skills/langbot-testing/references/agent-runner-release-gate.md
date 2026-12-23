# Runner 发布关卡

判断 runner 外部化是否满足发布条件时使用本参考文档。
目标不是枚举所有可能的提示词，而是通过确定性的正常路径用例覆盖产品能力和信任边界，
将罕见的负面分支留给单元及契约测试。

## 覆盖策略

将发布关卡视为五层：

| 层 | 目的 | 主要资产 |
| --- | --- | --- |
| 契约关卡 | 无浏览器地验证协议、SDK、认证、存储及插件处理函数行为。 | `agent-runner-fixture-contract`、`agent-runner-behavior-matrix`、`agent-runner-ledger-invariants`、`agent-runner-ledger-stress`、`agent-runner-ledger-contention`、`agent-runner-runtime-chaos`、`agent-runner-ledger-concurrency`，以及涉及仓库的单元和契约测试。 |
| 环境预检 | 在高成本浏览器用例启动前，证明所选实时实例已配置完整关卡所需条件。 | `agent-runner-live-install`、`agent-runner-qa-debug-chat`、`agent-runner-release-preflight`。 |
| 夹具关卡 | 证明确定性插件、RAG、多模态及 MCP 夹具已安装并注册。 | `plugin-e2e-smoke`、`langrag-kb-retrieve`、`mcp-stdio-register`。 |
| Local-agent 能力关卡 | 通过 WebUI Debug Chat 证明面向用户的正常 local-agent 路径。 | `local-agent-gate` 用例。 |
| 外部测试工具关卡 | 证明 ACP 能通过 WebUI Debug Chat 路径执行外部编码智能体。 | `acp-agent-runner-debug-chat`。 |

运行完整发布关卡：

```bash
rtk bin/lbs suite run agent-runner-release-gate --dry-run --json
rtk bin/lbs suite plan agent-runner-release-gate
rtk bin/lbs suite start agent-runner-release-gate --run-id agent-runner-release-<date>
```

移除 `--dry-run` 或运行生成的逐用例命令之前，确认就绪状态及 `manual_check` 前置条件。
随后以下列命令结束：

```bash
rtk bin/lbs suite report agent-runner-release-gate --evidence-dir reports/evidence/agent-runner-release-<date>
```

若需快速检查早期阻塞项，运行：

```bash
rtk bin/lbs test run agent-runner-release-preflight --dry-run
```

对于代码级 Runner 探针，运行：

```bash
rtk bin/lbs test run agent-runner-behavior-matrix --dry-run
rtk bin/lbs test run agent-runner-fixture-contract --dry-run
rtk bin/lbs test run agent-runner-ledger-invariants --dry-run
rtk bin/lbs test run agent-runner-ledger-stress --dry-run
rtk bin/lbs test run agent-runner-ledger-contention --dry-run
rtk bin/lbs test run agent-runner-async-db-readiness --dry-run
rtk bin/lbs test run agent-runner-ledger-concurrency --dry-run
rtk bin/lbs test run agent-runner-runtime-chaos --dry-run
rtk bin/lbs test run agent-runner-live-install --dry-run
rtk bin/lbs test run agent-runner-qa-debug-chat --dry-run
```

`agent-runner-behavior-matrix` 通过 Host 结果规范化执行
`fixtures/agent-runner/qa-runner-behaviors.json` 中的确定性行为夹具。
无需模型 Provider 即覆盖正常完成输出、流式输出、空输出、格式错误的载荷及受控失败输出。

`agent-runner-fixture-contract` 导入源夹具 `fixtures/plugins/qa-agent-runner`，
使用 SDK 协议实体执行正常、流式及受控失败路径。
它证明确定性 QA runner 源码在实时安装/浏览器用例使用前可用。
`bin/lbs fixture check` 还验证相应
`fixtures/plugins/qa-agent-runner/dist/qa-agent-runner-0.1.0.lbpkg` 软件包存在且为 ZIP 软件包。

`agent-runner-live-install` 将该软件包上传至本地 LangBot 后端，
检查已安装 `qa/agent-runner` 且 `plugin:qa/agent-runner/default` 出现在流水线 runner 元数据中。
这是 API 集成关卡，而非 Debug Chat 执行证据。

`agent-runner-qa-debug-chat` 是确定性实时执行证据。
它使用由 `scripts/e2e/ensure-qa-agent-runner-pipeline.mjs` 创建的流水线，
预期 Debug Chat 通过 `plugin:qa/agent-runner/default` 返回 `QA_RUNNER_OK:<input>`。

`agent-runner-ledger-invariants` 是快速 Host 账本探针。
使用同步 SQLite，不需要浏览器或 `aiosqlite`，检查运行状态集合、终态验证、账本表/索引 DDL，
及最小插入/读取路径。

`agent-runner-ledger-stress` 为快速确定性压力基线。
它通过同步 SQLite 创建 100 个排队运行，并模拟五个 Runtime 各运行恰好领取一次。
不能替代异步/PostgreSQL 并发测试，但可快速发现模式及顺序回归。

`agent-runner-ledger-contention` 为本地写入争用探针。
使用文件型 SQLite 数据库、120 个排队运行及八个 worker 线程，
验证并发写入方下每个运行恰好被领取一次。仍不能替代异步/PostgreSQL 并发测试。

`agent-runner-async-db-readiness` 在运行异步 Host 账本 pytest 探针前，检查直接 `aiosqlite` 启动是否健康。

`agent-runner-ledger-concurrency` 是异步 Host pytest 探针。
它覆盖 `LANGBOT_REPO` 或 `../LangBot` 中选定的运行账本存储/API 认证测试。
如在任何测试结果出现前超时，且直接 `aiosqlite.connect()` 脚本同样挂起，
则将运行分类为故障排查 ID `aiosqlite-connect-hangs`，而非浏览器端到端测试失败。

`agent-runner-runtime-chaos` 运行 `LANGBOT_PLUGIN_SDK_REPO` 或源码树内 `LangBot/sdk` 的
SDK Runner Runtime 及拉取 API 处理函数测试。
每个探针在 `LBS_EVIDENCE_DIR` 下写入 `automation-result.json` 及探针日志。

## 正常路径矩阵

| 产品路径 | 用例覆盖 | 证明内容 |
| --- | --- | --- |
| 已认证 WebUI 会话 | `webui-login-state`、`agent-runner-release-preflight` | 浏览器配置文件可操作后续用例使用的同一后端。 |
| 通用 Pipeline Debug Chat | `pipeline-debug-chat` | 在诊断 runner 专属故障之前，WebUI Debug Chat 路径本身可用。 |
| 确定性 QA runner 安装 | `agent-runner-live-install` | 本地 `.lbpkg` Runner 软件包可安装并注册 runner。 |
| 确定性 QA runner Debug Chat | `agent-runner-qa-debug-chat` | 已安装 QA runner 无需模型 Provider 即通过 WebUI Debug Chat 执行。 |
| 必需 runner 插件 | `agent-runner-release-preflight` | `langbot-team/LocalAgent` 及 `langbot-team/ACPRunner` 对 Host 可见。 |
| 必需 QA 插件工具 | `plugin-e2e-smoke`、`agent-runner-release-preflight`、`qa-plugin-smoke-live-install` | 确定性 `qa_plugin_echo` 和 `qa_plugin_fail` 工具在工具循环及工具错误用例前暴露。 |
| 知识库夹具 | `langrag-kb-retrieve`、`local-agent-rag-debug-chat` | LangRAG 数据可查询，且 runner 插入检索上下文。 |
| 有效提示词桥接 | `local-agent-effective-prompt-debug-chat` | Host 提示词预处理到达 runner。 |
| 历史及压缩 | `local-agent-context-compaction-debug-chat` | runner 所有的历史预算保留可恢复的较早上下文。 |
| 流式 LLM | `local-agent-basic-debug-chat` | 默认流式路径返回可见答案。 |
| 非流式 LLM | `local-agent-nonstreaming-debug-chat` | 非流式适配器路径返回可见答案。 |
| 插件工具循环 | `local-agent-plugin-tool-call-debug-chat` | 能够函数调用的模型可经授权调用 Host 插件工具。 |
| 插件工具错误恢复 | `local-agent-tool-error-recovery-debug-chat` | 工具执行错误序列化为面向模型的工具结果，模型可输出最终答案而不是使运行失败。 |
| 并行插件工具批次 | `local-agent-parallel-tools-rag-compaction-debug-chat` | Local-agent 执行多次同轮插件工具调用，结合 RAG 及压缩历史返回两个结果。 |
| MCP 注册 | `mcp-stdio-register` | 确定性 stdio MCP 服务器已注册并暴露 `qa_mcp_echo`。 |
| MCP 工具循环 | `mcp-stdio-tool-call` | Local-agent 使用确定性 QA 假 Provider 通过相同工具循环调用已注册 MCP 工具。 |
| 多模态输入 | `local-agent-multimodal-debug-chat` | 图片上传及结构化输入到达 runner。 |
| 多模态加 RAG | `local-agent-rag-multimodal-debug-chat` | 存在结构化图片输入时 RAG 仍然有效。 |
| ACP 外部测试工具执行 | `acp-agent-runner-debug-chat` | ACP 执行已配置编码智能体并返回可见 Debug Chat 输出。 |

## 状态分类

各用例使用相同的最终结果类别：

- `pass`：可见 UI 行为和必需证据符合用例检查。
- `fail`：已配置产品路径可达，但 LangBot 或 runner 行为不正确。
- `blocked`：测试实例未针对该关卡配置，例如缺少流水线、错误 runner ID、
  缺少必需插件或无法访问 ACP 智能体 Runtime。
- `env_issue`：Runtime 依赖不健康，例如后端停机、Plugin Runtime 停机、Box 停机、
  Provider 路由不可用、API 密钥无效或选定路由缺少模型能力。
- `flaky`：路径可以通过，但运行遇到短暂网络、市场、上游 Provider 或时序问题，需要重跑及证据。

不要将 `blocked` 或 `env_issue` 计为产品通过。
它们是有用的发布信号，因为可防止产生虚假的信心。

## PR 关卡

浏览器发布运行之前，也应保持分支所涉及仓库内的代码级关卡通过：

```bash
# langbot-agent-runner
rtk uv run pytest -q

# LangBot/sdk (plugin SDK)
(cd sdk && rtk uv run pytest -q)

# langbot-skills saved Runner probes
rtk bin/lbs test run agent-runner-behavior-matrix --dry-run
rtk bin/lbs test run agent-runner-ledger-invariants --dry-run
rtk bin/lbs test run agent-runner-ledger-stress --dry-run
rtk bin/lbs test run agent-runner-async-db-readiness --dry-run
rtk bin/lbs test run agent-runner-ledger-concurrency --dry-run
rtk bin/lbs test run agent-runner-runtime-chaos --dry-run

# LangBot, target the touched package first, then broaden if shared behavior changed
rtk uv run pytest -q <targeted tests>
```

这些测试覆盖字段级协议一致性、SDK 代理行为、认证失败及不应依赖实时 Provider 的负面分支。
浏览器关卡随后证明正常用户路径仍能正确组合。

## 发布决策

对于 runner 外部化，仅在以下条件满足时接受发布候选：

- 每个涉及仓库的 PR 契约测试均通过。
- `agent-runner-release-preflight` 无阻塞且无环境问题。
- `agent-runner-release-gate` 的每个用例均有最终 `result.json`。
- 无任何 `pass` 结果缺少必需证据。
- 任何跳过用例均明确分类为 `blocked` 或 `env_issue`，具有具体责任方及后续行动。
