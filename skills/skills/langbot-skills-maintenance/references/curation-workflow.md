# 整理工作流程

当仓库开始积累重复用例、复制的步骤或重叠的故障排查条目时，使用该检查清单。

## 审计流程

1. 检查当前资源：
   - `bin/lbs case list`
   - `bin/lbs case list --json --priority p0 --automation`
   - `bin/lbs case list --ready`
   - `bin/lbs case list --machine-ready`
   - `bin/lbs suite list`
   - `bin/lbs fixture list`
   - `rg "sandbox|provider|pipeline|plugin|knowledge|mcp" skills`
   - `rg "If .* fails|Known Pitfalls|Debug Chat|/api/v1" skills`
2. 按意图而非文件路径将相近资源分组：
   - 面向用户的场景
   - 后端或服务商依赖
   - 故障特征
   - 通过/失败证据
3. 选定唯一权威归属：
   - 稳定操作流程放置于 `references/`。
   - 确定性的文件及软件包归 `fixtures/`，并在 `fixtures/fixtures.json` 中登记。
   - 重复的故障特征放置于 `troubleshooting/`。
   - 可运行的 QA 路径放置于 `cases/`。
   - 可复用的 QA 路径组合放置于 `suites/`。
   - 技能入口放置于 `SKILL.md`。

## 合并或拆分

两个文件的触发条件、根因和修复方式相同时进行合并。保留更完善的 ID，并将缺少的特征迁入。

如果文件混合无关故障模式或需要不同修复措施，则进行拆分。每个故障排查 ID 应对应一条诊断路径。

若多个用例需要相同提示词、UI 路径或日志解释，将重复步骤从用例移入参考文档。

当开发者反复运行同一组有序用例时，新增或更新测试套件。勿将用例步骤复制到套件，使用
`bin/lbs suite plan <suite-id>` 展开组合。
端到端验证套件可用性时，使用 `bin/lbs suite start <suite-id>`
及 `bin/lbs suite report <suite-id> --evidence-dir <dir>`。

当用例依赖确定性文件、插件包或本地测试服务器时，新增或更新 `fixtures/fixtures.json`。
清单应使用归属技能下的仓库相对路径，不包含机器专用绝对路径。

添加调试聊天 Playwright 自动化时，复用 `scripts/e2e/lib/debug-chat.mjs` 进行导航、提示词发送、
响应叶节点匹配及已知故障分类。尽量将用例专属提示词及预期哨兵标记置于用例 YAML 自动化字段中。

## 用例审查

对每个变更用例：

1. 确认 `steps` 描述执行内容，而非底层实现的每条命令。
2. 确认 `checks` 包含可观察的 UI、日志、网络或文件系统证据。
3. 确认 `diagnostics` 是回退调查提示，而非通过标准。
4. 确认 `priority`、`risk`、`ci_eligible` 和 `evidence_required` 与实际可重复性及证据要求一致。
5. 在 `env` / `automation_env` 中放置必需环境变量；在 `env_any` / `automation_env_any` 中放置择一选项，例如 URL 或名称。
6. 确认链接的 `skills`、`troubleshooting` ID 存在。
7. 运行：

   ```bash
   bin/lbs validate
   bin/lbs index --check
   bin/lbs index
   bin/lbs test plan <case-id>
   ```

## 最终门禁

交接之前：

- `git diff --stat` 应显示聚焦的变更集合。
- `skills.index.json` 只能通过 `bin/lbs index` 重新生成。
- 新资源不得包含本地凭据、OAuth 令牌、API 密钥或复制的 localStorage 值。
- 最终说明应标明运行过的检查，以及变更了哪些用例或故障排查 ID。
