# LangBot 插件

[LangBot](https://github.com/langbot-app/LangBot) 的官方及示例插件，维护于 `plugins/` 目录。

每个插件为独立软件包，拥有自己的 `manifest.yaml`、依赖及 README。从 [LangBot Space](https://space.langbot.app/market?type=plugin) 安装插件，或在插件目录中执行 `lbp build`。

## 目录结构

生成的源码索引参见 [catalog.json](catalog.json)，独立测试、打包及 Marketplace 发布参见 [RELEASING.md](RELEASING.md)。
插件不包含在 Core 发布制品中。

- `Runner/`：Agent Runner 及事件处理器。
- `KnowledgeEngine/`：知识引擎集成。
- `misc/`：命令、工具、事件监听器、页面及其他插件。

## Runner

- [ACPAgentRunner](Runner/acp-agent-runner/README.md)
- [ClaudeCodeAgent](Runner/claude-code-agent/README.md)
- [CodexAgent](Runner/codex-agent/README.md)
- [CozeAgent](Runner/coze-agent/README.md)
- [DashScopeAgent](Runner/dashscope-agent/README.md)
- [DeerFlowAgent](Runner/deerflow-agent/README.md)
- [DifyAgent](Runner/dify-agent/README.md)
- [LangflowAgent](Runner/langflow-agent/README.md)
- [LocalAgent](Runner/LocalAgent/README.md)
- [MulticaAgent](Runner/multica-agent/README.md)
- [N8nAgent](Runner/n8n-agent/README.md)
- [RunnerDemo](Runner/RunnerDemo/README.md)
- [TboxAgent](Runner/tbox-agent/README.md)
- [WeKnoraAgent](Runner/weknora-agent/README.md)

## KnowledgeEngine

- [DifyDatasetsConnector](KnowledgeEngine/DifyDatasetsConnector/README.md)
- [FastGPTConnector](KnowledgeEngine/FastGPTConnector/README.md)
- [LangRAG](KnowledgeEngine/LangRAG/README.md)
- [LongTermMemory](KnowledgeEngine/LongTermMemory/README.md)
- [RAGFlowConnector](KnowledgeEngine/RAGFlowConnector/README.md)
- [WeKnoraConnector](KnowledgeEngine/WeKnoraConnector/README.md)

## misc

- [AgenticRAG](misc/AgenticRAG/README.md)
- [AgentTeam](misc/AgentTeam/README.md)
- [AIImagePlugin](misc/AIImagePlugin/README.md)
- [AutoTranslate](misc/AutoTranslate/README.md)
- [DailyLimitPlugin](misc/DailyLimitPlugin/README.md)
- [EssentialCommands](misc/EssentialCommands/README.md)
- [FAQManager](misc/FAQManager/README.md)
- [GeneralParsers](misc/GeneralParsers/README.md)
- [GitHubKit](misc/GitHubKit/README.md)
- [GoogleSearch](misc/GoogleSearch/README.md)
- [GroupChatSummary](misc/GroupChatSummary/README.md)
- [HandoffBridge](misc/HandoffBridge/README.md)
- [HelloPlugin](misc/HelloPlugin/README.md)
- [HumanTakeover](misc/HumanTakeover/README.md)
- [KeywordAlert](misc/KeywordAlert/README.md)
- [LeadCapture](misc/LeadCapture/README.md)
- [MCBotPlugin](misc/MCBotPlugin/README.md)
- [PowerContext](misc/PowerContext/README.md)
- [QWeather](misc/QWeather/README.md)
- [ScheNotify](misc/ScheNotify/README.md)
- [StickerHub](misc/StickerHub/README.md)
- [SysStatPlugin](misc/SysStatPlugin/README.md)
- [TavilySearch](misc/TavilySearch/README.md)
- [URLSummary](misc/URLSummary/README.md)
- [WebSearch](misc/WebSearch/README.md)
- [WordFSRS](misc/WordFSRS/README.md)
- [XmasHat](misc/XmasHat/README.md)

## 部署：专用与共享部署

插件以**专用**（每个安装有独立 worker）或**共享**（一个 worker 内，一个 `BasePlugin` 及每个声明组件的一个对象服务同一制品摘要的全部安装）方式运行。
共享部署按插件选择加入，必须具备两个 manifest 字段：

```yaml
execution:
  python: {path: main.py, attr: Plugin}
  sharedRuntime: shared-runtime-v1
  componentModel: stateless-v1
```

只有 `sharedRuntime` 而没有 `componentModel: stateless-v1` 不具备资格。规范契约详见
[`sdk/docs/stateless-components.md`](../sdk/docs/stateless-components.md)：
组件对象为进程级单例，`initialize()` 每 worker 运行一次且不接触租户配置，
配置及凭据按调用解析，进程缓存内租户状态以完整安装绑定为键并在 `on_installation_revoked()` 中释放，组件必须可重入，阻塞工作不得占用共享事件循环。
仅添加 manifest 字段并不足够，源码审核及并发测试必须证明实现遵循契约。

此处 40 个插件中的 37 个声明共享部署。`Runner/acp-agent-runner`、`Runner/claude-code-agent` 及
`Runner/codex-agent` 保持专用：各自启动进程全局守护进程中心，将 worker 的 `HOME` 凭据以符号链接方式放入每个运行的 home，并共享同一工作区根目录，因此单进程服务两个安装需要先具备 Host/SDK 代理及双工进程 API（参见 `Runner/acp-agent-runner/docs/SHARED_RUNTIME_BLOCKERS.md`）；有意不计划为这三个插件适配共享模式，专用 manifest 为受支持配置。

每个声明共享部署的插件均交付 `SHARED_RUNTIME.md`，说明哪些状态按调用创建、哪些以绑定为键并在撤销后释放及已知限制，并附带使两个安装绑定通过同一对象图的测试。
`misc/*` 测试集通过 `../.github/workflows/plugins-misc-tests.yml` 在 CI 中执行（每插件一个虚拟环境及解释器，依赖来自该插件的 `requirements.txt`）；Runner 插件集通过 `Runner/tests/test_migrated_runners.py` 中的隔离解释器测试工具运行。
声明不等于认证：[`SHARED_SOURCE_LEDGER.md`](SHARED_SOURCE_LEDGER.md) 记录每个候选的已提交源码树，并未声称其中任何插件已认证或通过真实验收。

## 开发

构建或运行插件时使用插件目录作为工作目录；仓库根目录并非插件。[Runner/README.md](Runner/README.md) 记录 Runner 开发与测试方法。

完整官方插件目录现位于 LangBot。来源及发布边界参见 [MIGRATION.md](MIGRATION.md)。原演示仓库原地重命名。外部 Runner、LocalAgent 与 LangRAG 的源码历史使用 Git subtree 导入；现有插件 ID 及作者保持不变。

[插件文档](https://docs.langbot.app)
