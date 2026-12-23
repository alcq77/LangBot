---
name: langbot-testing
description: 通过浏览器自动化、调试聊天探测及辅助日志验证 LangBot Agent 与 WebUI 流程。用于验证已配置的 LangBot 前端、流水线调试聊天、模型服务商设置及测试按钮、机器人与知识库 UI 流程，或排查 LangBot 端到端测试失败。
---

# LangBot 测试

使用 `bin/lbs` 进行 Agent 与浏览器（WebUI）QA。登录及基础调试聊天检查从
`bin/lbs suite plan browser-smoke` 开始。
`lbs` 将模拟模型响应及后端日志分类委托给 `mock_llm` 和 `log_scan`。
对于代码变更，从[针对性 pytest 测试映射](../../../tests/README.md#find-a-focused-test-for-a-change)
或[诊断单个后端用例](../../../tools/README.md#run-one-regression-case)开始。
使用这些结果缩小浏览器故障范围。WebUI 通过仍要求提供已保存用例的 UI 证据。

## 路由

- **通用 WebUI 测试**：阅读 `references/web-ui-testing.md`。
- **流水线调试聊天**：阅读 `references/pipeline-debug-chat.md`。
- **Dify Runner**：阅读 `references/dify-agent-runner.md`。
- **模型服务商设置或测试按钮**：阅读 `references/model-provider-testing.md`。
- **插件安装/运行时/工具/页面冒烟**：阅读 `references/plugin-e2e-smoke.md`。
- **Local Runner**：阅读 `references/local-agent-runner.md`。
- **Local Runner 路径覆盖**：阅读 `references/local-agent-runner-coverage.md`。
- **代码变更后的差异感知 Runner QA**：阅读 `references/agent-runner-qa-workflow.md`。
- **Runner 发布准入**：阅读 `references/agent-runner-release-gate.md`。
- **沙箱支持的技能编写**：阅读 `references/sandbox-skill-authoring.md`。
- **LangRAG 知识库**：阅读 `references/langrag-knowledge-base.md`。
- **MCP stdio 工具测试**：阅读 `references/mcp-stdio-testing.md`。
- **性能、可靠性或混沌探测**：阅读 `references/performance-reliability-testing.md`。
- **跨仓库 Workspace 及发布准入**：阅读 `references/workspace-release-testing.md`。
- **通过 MCP（而非直接 HTTP）操作真实实例**：使用 `langbot-mcp-ops` 技能。实例在 `http://<host>:5300/mcp` 暴露 MCP 服务（复用 API 密钥）。适合通过程序设置机器人、流水线及模型作为测试数据。
- **已知故障与修复**：阅读 `references/troubleshooting.md`。
- **可复用测试组**：手动组装用例集前执行 `bin/lbs suite list` 和 `bin/lbs suite plan <suite-id>`。

## 规则

- 先阅读 `../.env`，并使用 `LANGBOT_FRONTEND_URL` 及 `LANGBOT_BACKEND_URL`，而非硬编码端口。
- 若独立前端开发服务器正在运行，`LANGBOT_FRONTEND_URL` 可指向 `LANGBOT_DEV_FRONTEND_URL`；否则可指向后端 WebUI。
- 测试前确认前端及后端实际正在运行。
- 执行大量使用测试数据的 MCP、RAG、多模态或插件冒烟测试前运行 `bin/lbs fixture check`。
- 对 Runner 外部化发布检查，先运行 `bin/lbs test run agent-runner-release-preflight`，再运行完整 `agent-runner-release-gate` 测试集，以便将配置阻碍与产品故障区分。
- 阅读 `bin/lbs test plan <case-id>` 中的 `Manual Readiness`；`manual_check` 表示声明的先决条件或设置仍需操作员在本次运行确认。
- 使用由 `langbot-env-setup` 准备的已认证浏览器配置文件。
- 输出不得暴露 API 密钥、OAuth 密钥、令牌或 localStorage 令牌值。
- 可见 UI 结果与后端日志或网络行为核对前，WebUI 测试尚未完成。
- 未提供 `metrics` 证据以及未清晰区分 LangBot 开销与外部服务商/工具/网络耗时，性能结果尚未完成。
- 未记录故障范围、清理及恢复检查，混沌或可靠性测试结果尚未完成。
- 对于测试集，使用 `bin/lbs suite start <suite-id>` 创建证据根目录、每个用例的目录及 `suite-start.json`/`suite-start.md` 交接文件；使用 `bin/lbs test result <case-id>` 写入每个用例的最终 `result.json`，然后运行 `bin/lbs suite report <suite-id> --evidence-dir <dir>`。
- 在 `test result --evidence` 覆盖用例的 `evidence_required` 中每个值前，不要把用例标为 `pass`。
- 针对特定 Runner 的调试聊天用例，使用 `automation_pipeline_url_env` / `automation_pipeline_name_env` 声明的对应流水线环境变量；不得无声复用通用 `LANGBOT_PIPELINE_URL`。
