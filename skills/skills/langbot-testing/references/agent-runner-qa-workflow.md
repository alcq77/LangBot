# Runner QA 工作流程

Agent 完成 Runner 相关代码并进入测试阶段时，使用此工作流程。

## 顺序

1. 使用 `rtk git status --short` 及 `rtk git diff --stat` 检查已变更仓库。
   同时执行 `rtk git diff --name-only`，存在未跟踪文件时执行
   `rtk git ls-files --others --exclude-standard`，避免遗漏新增探测、测试数据及用例。
2. 选择最小相关检查：
   - 先进行快速契约探测。
   - 再执行针对性仓库测试。
   - 只有契约探测通过或明确分类后，才进行浏览器用例。
3. 从已保存资产开始：
   - `rtk bin/lbs test recommend`
   - `rtk bin/lbs suite plan agent-runner-release-gate`
   - `rtk bin/lbs case list --tag agent-runner`
   - `rtk bin/lbs trouble search agent-runner`
4. 浏览器用例之前运行探测：
   - `rtk bin/lbs test run agent-runner-fixture-contract --dry-run`
   - 本地 LangBot 后端可用且允许安装 QA 测试数据时，使用 `rtk bin/lbs test run agent-runner-live-install --dry-run`。
   - WebUI 真实执行需要无模型服务商的确定性覆盖时，使用 `rtk bin/lbs test run agent-runner-qa-debug-chat --dry-run`。
     此用例首先运行设置自动化：安装 QA Runner fixture，创建/更新 QA Chat，写入特定用例的 Chat 环境变量，然后执行调试聊天。
   - `rtk bin/lbs test run agent-runner-ledger-invariants --dry-run`
   - `rtk bin/lbs test run agent-runner-ledger-contention --dry-run`
   - `rtk bin/lbs test run agent-runner-runtime-chaos --dry-run`
   - 已知异步 DB 就绪状态良好时，使用 `rtk bin/lbs test run agent-runner-ledger-concurrency --dry-run`。
5. 只有环境预检之后才运行浏览器发布路径：
   - `rtk bin/lbs test run agent-runner-release-preflight --dry-run`
   - `rtk bin/lbs suite start agent-runner-release-gate --run-id <id>`

仅在确认当前测试实例的就绪情况及 `manual_check` 先决条件后移除 `--dry-run`。

## 差异分诊

根据变更路径选择检查。从匹配差异的最具体一行开始，仅当共享契约改变时增加相邻行。
通常应先执行 `rtk bin/lbs test recommend`，使用下表仅审核或调整生成列表。

| 变更路径或区域 | 首选检查 | 何时添加浏览器用例 |
| --- | --- | --- |
| `LangBot/src/langbot/pkg/agent/runner/*`、`tests/unit_tests/agent/test_result_normalizer.py`、协议/结果/上下文/资源构建器 | `rtk bin/lbs test run agent-runner-fixture-contract --dry-run`；`rtk bin/lbs test run agent-runner-behavior-matrix --dry-run`；相关 LangBot 单元测试 | 结果形态、用户可见 Runner 输出或调试聊天交付改变：添加 `pipeline-debug-chat` 或 `local-agent-basic-debug-chat`。 |
| `LangBot/src/langbot/pkg/entity/persistence/agent_run.py`、`run_journal.py`、运行台账存储/API/授权测试、领取/租约/状态代码 | `rtk bin/lbs test run agent-runner-ledger-invariants --dry-run`；`rtk bin/lbs test run agent-runner-ledger-stress --dry-run`；`rtk bin/lbs test run agent-runner-ledger-contention --dry-run`；先执行 `rtk bin/lbs test run agent-runner-async-db-readiness --dry-run` 再执行 `rtk bin/lbs test run agent-runner-ledger-concurrency --dry-run` | 调试聊天运行生命周期、恢复或可见完成改变：添加 `local-agent-basic-debug-chat`。 |
| `sdk/src/langbot_plugin/api/entities/builtin/runner/*`、`api/proxies/agent_run_api.py`、Runtime pull 处理器、插件管理器/Runtime IO | `rtk bin/lbs test run agent-runner-runtime-chaos --dry-run`；`rtk bin/lbs test run agent-runner-behavior-matrix --dry-run`；针对性 SDK pytest | 运行时交付或工具调用接口改变：添加 `agent-runner-release-preflight`，再添加 `local-agent-basic-debug-chat`。 |
| `langbot-agent-runner/*/components/runner/*`、外部 Runner daemon/客户端代码、ACP/Codex/Claude Runner 命令包装器 | 仓库本地针对性测试；`rtk bin/lbs test run agent-runner-runtime-chaos --dry-run`；`rtk bin/lbs test run agent-runner-release-preflight --dry-run` | ACP 或外部编码 Runner 行为改变：添加 `acp-agent-runner-debug-chat`。 |
| 提示词预处理、生效提示词、流水线 AI 配置、Runner 绑定/默认 Runner 迁移 | `rtk bin/lbs test run agent-runner-behavior-matrix --dry-run`；针对性 LangBot 流水线/Agent 测试 | Runner 读取 Host 提供的提示词或已保存 Runner 配置：添加 `local-agent-effective-prompt-debug-chat`。 |
| 上下文窗口、转录、历史/事件状态、压缩、检查点/引导 | `rtk bin/lbs test run agent-runner-behavior-matrix --dry-run`；针对性 LangBot Agent 状态/上下文测试 | 多轮记忆、压缩或引导行为改变：添加 `local-agent-context-compaction-debug-chat`，对于引导专属变更加上 `local-agent-steering-debug-chat`。 |
| 插件工具授权、Host 工具列表、MCP 工具桥、函数调用转换 | `rtk bin/lbs test run agent-runner-behavior-matrix --dry-run`；针对性插件/MCP/工具测试 | 工具执行对用户可见：添加 `local-agent-plugin-tool-call-debug-chat`；MCP 专属变更先添加 `mcp-stdio-register`，再添加 `mcp-stdio-tool-call`。 |
| RAG 上下文注入、知识库检索、资源打包 | 针对性 LangBot RAG/资源测试；Runner 输入形态改变时运行 `rtk bin/lbs test run agent-runner-behavior-matrix --dry-run` | Runner 答案应包含检索上下文：添加 `langrag-kb-retrieve` 和 `local-agent-rag-debug-chat`。 |
| 流式/非流式适配器、服务商消息转换、图片或多模态载荷 | `rtk bin/lbs test run agent-runner-behavior-matrix --dry-run`；针对性服务商/流水线测试 | 用户可见传输改变：按差异添加 `local-agent-basic-debug-chat`、`local-agent-nonstreaming-debug-chat` 或 `local-agent-multimodal-debug-chat`。 |
| 仅 `langbot-skills` 用例、探测、测试数据、参考文档、模式或 CLI 计划代码 | `rtk bin/lbs validate`；相关 `rtk bin/lbs test plan <case-id>`，或支持时使用 `rtk bin/lbs test run <probe-id> --dry-run` | 除非编辑的资产自身改变待验证浏览器路径，否则不运行浏览器用例。 |

若差异跨越超过两行，或同时涉及协议、台账、SDK 运行时及浏览器可见 Runner 行为，则停止尝试手工挑选极小测试集，使用 `agent-runner-release-gate`。

## 建议最小集合

- 仅协议或归一化：`agent-runner-fixture-contract`、`agent-runner-behavior-matrix`，加上针对性仓库单元测试。
- 仅台账持久化：`agent-runner-ledger-invariants`、`agent-runner-ledger-stress`、`agent-runner-ledger-contention` 及 `agent-runner-async-db-readiness`；仅在异步 DB 就绪检查通过后运行 `agent-runner-ledger-concurrency`。
- 仅 SDK Runtime：`agent-runner-runtime-chaos` 加针对性 SDK pytest。
- Local Agent 用户路径：`agent-runner-release-preflight` 后接 `local-agent-basic-debug-chat`；仅当差异涉及相应契约时添加特定 RAG/工具/MCP/上下文/多模态用例。
- 外部 ACP Runner 路径：`agent-runner-release-preflight` 后接 `acp-agent-runner-debug-chat`。

## 资产规则

- 若缺少稳定产品路径，新增一个 `cases/*.yaml` 文件。
- 若缺少非 UI 不变式或压力检查，新增一个 `mode: probe` 用例及 `probes/` 下的一个脚本。
- 故障重复时，新增一个 `troubleshooting/*.yaml` 条目。
- 保持探测脚本确定性。优先使用标准库、现有仓库测试及本地测试数据，而非真实服务商调用。
- 不能仅凭 API/curl/探测证据将浏览器用例标为通过。

## 结果分类

- `pass`：声明的检查及必需证据通过。
- `fail`：产品或契约行为不正确。
- `env_issue`：目标因运行时依赖失败而无法运行，如 Host 台账测试开始前 `aiosqlite.connect()` 挂起。
- `blocked`：缺少所需流水线、插件、凭据或测试数据。
- `flaky`：证据显示临时不稳定，需要重跑。

## 维护门禁

新增或编辑 QA 资产后：

```bash
rtk bin/lbs validate
rtk bin/lbs index
rtk npm test
```

仅提交可复用资产及代码。不要提交 `reports/evidence/*` 运行输出。
