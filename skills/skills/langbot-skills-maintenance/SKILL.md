---
name: langbot-skills-maintenance
description: 以尽量少的重复内容维护 LangBot 技能目录（LangBot 仓库中的 skills/）。用于添加、编辑或审计技能、参考文档、用例、故障排查条目、索引，以及定期执行此目录的熵控制检查。
---

# LangBot 技能维护

修改此仓库中的可复用资源之前，使用本技能。

## 工作流程

1. 读取 `AGENTS.md`、`skills/.env` 及相关现有技能文件。
2. 对变更分类：
   - `SKILL.md` 用于路由及简洁操作规则。
   - `references/*.md` 用于权威的详细工作流程。
   - `cases/*.yaml` 用于可执行测试计划骨架。
   - `suites/*.yaml` 用于可复用的用例 ID 组合。
   - `fixtures/fixtures.json` 用于确定性测试数据的就绪元数据。
   - `reports/evidence/<run-id>/automation-result.json` 为自动化输出，
     `reports/evidence/<run-id>/result.json` 为最终判定输出；二者均不属于应提交的目录资源。
   - `troubleshooting/*.yaml` 用于一种可复用的故障模式。
3. 新增文件前先搜索现有资源：
   - `rg "<feature|error|case id>" skills`
   - `bin/lbs case list`
   - `bin/lbs suite list`
   - `bin/lbs fixture list`
4. 详细内容集中在唯一权威位置，从用例或路由条目链接到它。
5. 编辑后运行 `AGENTS.md` 中的检查。

## 熵控制规则

- 根因相同时优先扩展已有参考文档或故障排查条目。
- 用例保持简短：设置、操作、证据及通过/失败检查。当已有参考文档时，不要粘贴长提示词或调试记录。
- 将可由机器检查的输入放入 `env`、`automation_env` 或测试数据；
  把运维人员确认的假设放入 `preconditions`，使 `test plan` 可以显示 `manual_check`。
- 测试套件保持简短：标题、意图、标签和有序用例 ID。不在套件内重复用例步骤。
- 测试数据清单仅保留事实：ID、标题、路径、种类及相关用例 ID。不写入环境专用绝对路径。
- 故障排查条目保持聚焦：症状、特征、可能根因、修复措施及相关资源。
- 不硬编码本地端口、浏览器配置文件路径、密钥、令牌或服务商密钥。
- 使用 `bin/lbs index --check` 验证已提交的索引是否最新，不修改索引；
  需要重新生成时运行 `bin/lbs index`。

定期审计仓库时，读取 `references/curation-workflow.md`。
