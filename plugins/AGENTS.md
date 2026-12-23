# AGENTS.md（plugins/）

官方 LangBot 插件，从已归档的 `langbot-app/langbot-plugins` 仓库迁移（见 `MIGRATION.md`）。
仓库通用规则位于 `../AGENTS.md`；插件编写流程为 `langbot-plugin-dev` 技能；
作者文档位于 `../docs/en/plugin/dev/`。

## 布局

- `Runner/`、`KnowledgeEngine/`、`misc/<plugin>/`：每个目录为独立软件包，拥有自己的 `manifest.yaml`、依赖、测试和 README。
- `catalog.json`：生成的机器索引（在仓库根目录执行 `python plugins/scripts/check_catalog.py --write`）。
  `README.md` 是供人阅读的索引。
- `RELEASING.md`：测试、打包及市场发布规则。
- `MIGRATION.md`、`SHARED_SOURCE_LEDGER.md`、`SOURCE.json`：历史迁移证据；普通变更不得编辑它们。

## 规则

- Core 与插件共享检出目录而非发布版本。绝不可将插件依赖加入 Core 的 `pyproject.toml`、
  在 Core 中导入插件代码，或将此源码树包括在 Core 制品中。
- 切勿在仓库根目录或 `plugins/` 执行 `lbp build` / `lbp publish`；
  应在单个插件目录内执行。
- 保持 `metadata.author`、`metadata.name` 及组件 ID 稳定。发布时提升插件清单（及项目）版本；
  绝不因插件变更提升 Core 版本。
- 每个插件保留自己的环境和锁文件；按照其 README 独立运行测试。CI：`.github/workflows/plugins-*.yml`。
- 组合流水线 EventListener 及事件 Runner 的桥接插件留在 `misc/`，仅含 Runner 的插件归 `Runner/`。
- 声明插件所需的最小 `spec.permissions`（`workspace_operations`、`capabilities`）；
  Runner 必须只向模型暴露 `ctx.resources.workspace_operations`。见 `../docs/en/plugin/dev/permissions.mdx`。
- 使用 Workspace API（`self.plugin.workspace`）、标准平台 API 与 `call_platform_api`，
  见 `../docs/en/plugin/dev/apis/`；插件运行时代码不得导入 Core（`langbot.*`）
  或调用 LangBot 自身 HTTP 路由绕过安装授权（测试脚本可以操作测试实例）。
- 切勿在文件系统上持久化数据（插件目录、`data/`、自行管理的 SQLite/JSON）。
  通过存储 API 持久化到 Core 数据库（`set_plugin_storage`、`set_workspace_storage`、
  Runner `ctx.state_set`、向量 API）；仅允许使用 `tempfile` 创建并在同次调用内删除的临时文件接触磁盘。
  见 `../docs/en/plugin/dev/apis/common.mdx` 的“Persistence Rules（持久化规则）”。
- 市场 README 约定：根目录 `README.md` 为英文，翻译放在 `readme/README_{lang}.md`，
  `metadata.label` / `description` 提供八种语言，并提供有效的 `repository` URL。

## 检查

```sh
python plugins/scripts/check_catalog.py
python plugins/scripts/test_repository.py
```
