# Agent 工作流程

LangBot monorepo 中的 `skills/` 存放 LangBot Agent 技能及 `lbs` QA 工具。
以下路径均相对此目录（从仓库根目录看为 `skills/skills/<name>/`）。全仓库规则位于 `../AGENTS.md`。

## 初始步骤

1. 使用本地 URL、路径、浏览器配置文件或代理默认值前，先阅读 `skills/.env`。
   若存在 `skills/.env.local`，则覆盖本机设置且不得提交。新机器应先将 `skills/.env.example` 复制到 `skills/.env.local`。
2. 从 `README.md` 的目录中选择最小且相关的技能（开发：`langbot-dev`、`langbot-plugin-dev`、`langbot-eba-adapter-dev`；运维：`langbot-mcp-ops`、`langbot-space-ops`、`langbot-deploy`；QA：`langbot-env-setup`、`langbot-testing`；本目录：`langbot-skills-maintenance`）。
3. 从头探索前，优先使用已有用例及故障排查条目。

## 编辑规则

- UI/浏览器测试是主要 QA 路径。API/curl 检查仅用于诊断，不可单独判定 UI 用例通过。
- 将技能放置在 `skills/<name>/` 下，并在 `README.md` 中列出新增技能。
- 保持 `SKILL.md` 简洁；将详细工作流程放入 `references/`。链接到 `../docs/`（公开文档）或 `../dev-docs/`（内部契约），而非复制正文。
- 将可复用的测试路径放入 `cases/*.yaml`。
- 新建或修改用例必须包含 `priority`、`risk`、`ci_eligible` 及 `evidence_required`，使 Agent 无须重读每个文件即可选择正确测试集。
- 对机器输入的多选一要求使用 `env_any` / `automation_env_any`，如 `LANGBOT_PIPELINE_URL|LANGBOT_PIPELINE_NAME`；不要把不同选项分别列为全部必需的环境变量。
- 将可复用的用例组放入 `suites/*.yaml`，而非在文档或 CLI 代码中硬编码测试集。
- 将不断积累的故障知识放入 `troubleshooting/*.yaml`。
- 不要在测试文档中硬编码本地端口；使用 `skills/.env` 变量及本机的 `skills/.env.local` 覆盖。
- 不要存储密钥、API 密钥、OAuth 令牌或 localStorage 令牌值。

## 必需检查

结构调整后执行：

```bash
bin/lbs validate
```

修改技能、用例或故障排查资产后执行：

```bash
bin/lbs index
```

使用 `bin/lbs env show` 检查默认值，使用 `bin/lbs env doctor` 诊断本地环境就绪情况。环境输出默认脱敏；不要通过打印原始密钥来绕过此机制。
`bin/lbs` 是生成的本地包装脚本。若全新检出时不存在，请先在本目录执行 `npm run bootstrap`；`npm install` 也会通过 `prepare` 重新生成。
针对 MCP、RAG、多模态或插件冒烟等大量使用测试数据的用例，先执行 `bin/lbs fixture check`。
通过 `bin/lbs case list --ready` 获取机器输入完整且无人工先决条件的用例。若希望保留 `manual-check` 候选并自行确认先决条件，则使用 `bin/lbs case list --machine-ready`。

执行已保存 QA 路径前，生成供 Agent 使用的计划：

```bash
bin/lbs test plan <case-id>
```

执行浏览器流程前，阅读计划中的就绪章节。缺少环境变量、自动化环境变量或测试数据未就绪，均表示用例尚未就绪，应标为 `blocked` 或先修复。
`manual_check` 表示机器输入已具备，但 Agent 必须在执行 UI 流程前验证声明的 `preconditions` 或 `setup` 项。不得在同一轮运行未检查这些事项时，将 `manual_check` 用例标为 `pass`。

执行一组已保存 QA 路径前，生成测试集计划：

```bash
bin/lbs suite plan <suite-id>
```

使用 `bin/lbs suite start <suite-id>` 创建共享的测试集运行 ID、测试集证据根目录、各用例证据目录及 `suite-start.json`/`suite-start.md` 交接文件。随后执行 `bin/lbs suite report <suite-id> --evidence-dir <dir>` 汇总用例结果。
自动化脚本写入 `automation-result.json`；收集必需证据后，使用 `bin/lbs test result <case-id> --result <status> --reason <text> --evidence-dir <dir> --evidence <comma-list>` 写入每个用例的最终 `result.json`。`pass` 结果必须纳入所有必需证据。
特定 Runner 的调试聊天用例应优先使用针对用例的流水线环境变量（如 `LANGBOT_LOCAL_AGENT_PIPELINE_URL`），而非通用的 `LANGBOT_PIPELINE_URL`；否则 Agent 可能意外测试错误的 Runner。
