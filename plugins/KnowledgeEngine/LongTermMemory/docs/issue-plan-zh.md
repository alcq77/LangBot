# LongTermMemory 问题规划

本文档记录 `langbot-longterm-memory` 插件后续优化计划。当前阶段的原则是：

- 不要求修改 LangBot core 或 langbot-plugin-sdk。
- 保持 LongTermMemory 作为插件实现，而不是把 memory 变成 LangBot 内置业务功能。
- 保留当前 L1/L2 两层架构，不急于引入 L0 goals、L3 procedural memory 等新事实层。
- 优先补齐生产可用性：写入策略、召回质量、治理、审计、整合、透明性。

## 当前定位

当前实现已经满足核心长期记忆闭环：

- L1 core profile：稳定事实，存储在 plugin storage，并注入 system prompt。
- L2 episodic memory：事件记忆，写入 vector DB，通过 metadata 做 scope 隔离和检索。
- 自动注入：PromptPreProcessing 阶段注入 L1，并基于当前消息自动召回少量 L2。
- 主动工具：`remember`、`recall_memory`、`update_profile`、`forget`。
- 管理命令：`!memory`、`!memory profile`、`!memory search`、`!memory list`、`!memory forget`、`!memory export`。
- 纠正机制：带 `correction` / `fact-update` / `clarification` 标签的新 episode 会尝试 supersede 相似旧 episode，降低旧记忆权重。

当前不会自动删除记忆：

- L1 profile 只有显式 `remove` 或覆盖才会改变。
- L2 episode 只有 `forget` 或 `!memory forget <episode_id>` 才会删除。
- superseded episode 仍然保留在 vector DB 中，只是 importance 降低并标记 `superseded_by`。
- time decay 只影响召回排序，不会硬删除。

## 设计立场

不建议把插件对外模型扩成多层：

- 不新增 L0 Active Goals 作为 LongTermMemory 的核心层。
- 不新增 L3 Procedural Memory 作为 LongTermMemory 的核心层。
- goals / tasks 更像独立任务管理或个人助手插件，不应塞进长期记忆插件第一阶段。
- procedural knowledge 可暂时用 L1 notes、session profile 或 L2 summary episode 表达。

推荐模型仍然是：

- L1：当前稳定事实和画像。
- L2：可追溯事件和历史。
- Derived views：摘要、索引、候选记忆、归档状态、审计日志、supersede 关系。这些是派生能力，不是新的事实来源。

## 问题 1：明确 L1/L2 记忆写入策略

优先级： P0

### 背景

当前工具已有基本说明，但模型仍可能过度调用 `remember`，或把稳定偏好写成 L2 episode，把短期事件写进 L1 profile。长期运行后，这会带来噪声和画像污染。

### 目标

明确告诉模型：

- 什么时候写 L1。
- 什么时候写 L2。
- 什么时候不要写。
- 纠正类信息如何同时处理 profile 和 episode。

### 范围

更新以下位置：

- `components/tools/remember.yaml`
- `components/tools/update_profile.yaml`
- `components/tools/recall_memory.yaml`
- `components/event_listener/memory_injector.py` 中的注入说明
- `README.md` 的 usage / best practices 部分

### 建议策略

L1 profile 只保存稳定、低频、当前有效的事实：

- 姓名、身份、长期偏好。
- 长期沟通风格。
- 群聊或会话长期约定。
- 用户明确纠正后的当前事实。

L2 episode 保存有时间语义、历史价值或上下文价值的事件：

- 计划、行程、近期状态。
- 某次对话中的决定。
- 用户明确希望以后参考的事件。
- 纠正发生的历史记录。

不要保存：

- 一次性寒暄。
- 临时情绪，除非用户明确希望记住。
- 敏感隐私、密钥、凭证、一次性验证码。
- 可能伤害用户或他人的推断性标签。
- 未经确认的群聊八卦或第三方隐私。

### 验收标准

- Tool prompts 对 L1/L2 边界表述一致。
- README 中有 `When to write L1 / L2 / nothing` 小节。
- 至少包含中文群聊和个人私聊示例。
- 纠正类信息的处理规则清晰：更新 L1，必要时写 L2 保留历史。

### 非目标

- 不引入自动记忆提取。
- 不修改 LangBot core 或 SDK。

## 问题 2：新增记忆知识库健康检查

优先级： P0

### 背景

L2 依赖 metadata filter 做隔离。README 已说明 Milvus / pgvector 等固定 schema 后端不适合当前实现，但用户仍可能误配。仅靠文档提醒不够。

### 目标

增加运行时健康检查，帮助用户确认当前 pipeline 的 memory KB 是否可用且隔离可靠。

### 提议命令

```text
!memory health
```

### 检查

- memory KB 是否已创建。
- memory KB 是否绑定到当前 pipeline。
- embedding model 是否配置。
- 当前 vector backend 是否能在写入后通过 `user_key` metadata filter 正确检索。
- `vector_list` / `vector_delete` 是否能按 filter 工作。

### 建议探测

写入两条临时 probe：

- `user_key = health_probe_a`
- `user_key = health_probe_b`

然后分别按 user_key 查询，确认不会串 scope。最后删除 probe。

### 验收标准

- `!memory health` 输出 `OK`、`WARN` 或 `ERROR`。
- filter probe 失败时，明确提示该后端不适合 LongTermMemory。
- health check 不会留下 probe 记忆。
- README 安装步骤中增加 health check 建议。

### 非目标

- 不要求 LangBot core 暴露 vector backend capability API。
- 不强制阻止用户使用不兼容后端，但要给出明确风险提示。

## 问题 3：通过混合搜索及精确匹配回退改善情景召回

优先级： P1

### 背景

当前 L2 recall 主要依赖 vector similarity，再叠加 recency、importance、speaker、update signal。中文群聊、人名、ID、短标签、episode_id 等场景下，纯向量召回可能不稳定。

LangBot 的 vector API 已支持 `search_type`、`query_text`、`vector_weight`。Chroma 和 SeekDB 已有 hybrid / full-text 能力，插件可以优先使用，不需要改 core。

### 目标

提升 recall 稳定性，特别是：

- 中文短词。
- 人名和群成员名。
- sender_id / sender_name。
- tags。
- episode_id。
- 精确事件名称。

### 范围

- `MemoryStore.search_episodes`
- `LongTermMemoryEngine.retrieve`
- `recall_memory` tool 参数和文档
- `memory_engine.yaml` retrieval / creation schema

### 提议配置

```yaml
retrieval_strategy: vector | hybrid | auto
vector_weight: 0.7
exact_match_boost: true
```

Default should be `auto`:

- 后端支持混合搜索或混合搜索成功时使用它；
- 混合搜索失败时回退向量检索。

### 验收标准

- 自动 L2 召回及 `recall_memory` 均支持配置策略。
- 混合模式将 `query_text` 传给 `vector_search`。
- 按 episode_id 精确匹配可以无需依赖嵌入即可找到情景记忆。
- 按 sender_name / tags 精确匹配可提升或纳入结果。
- 若混合搜索失败，召回回退至向量检索并记录警告。

### 非目标

- 不实现新的 CJK tokenizer。
- 不引入外部 search service。

## 问题 4：新增情景记忆生命周期状态

优先级： P1

### 背景

当前只有 delete 和 supersede。旧记忆不会自动删除，superseded episode 仍可能被召回，只是权重降低。长期运行后，需要更清晰的生命周期。

### 目标

为 L2 episode 增加生命周期状态，避免默认召回过期或被整合的记忆，同时保留可追溯性。

### 提议状态

```text
active
superseded
archived
deleted
```

Recommended semantics:

- `active`: 默认可召回。
- `superseded`: 默认不召回，或强降权；管理命令可查。
- `archived`: 普通 recall 不返回；管理命令可查。
- `deleted`: 物理删除或 tombstone，取决于审计策略。

### 范围

- episode metadata 增加 `status`
- auto-supersede 时设置旧 episode `status=superseded`
- recall 默认过滤 `status=active`
- 管理命令支持 `--include-superseded` 和 `--include-archived`

### 验收标准

- 新写入 episode 默认 `status=active`。
- superseded episode 默认不会进入自动 recall。
- `!memory list --include-superseded` 可以查看旧记忆。
- `!memory search` 默认只查 active，可选包含 archived/superseded。

### 非目标

- 不默认自动物理删除。
- 不要求历史数据迁移；缺失 status 的旧数据可视为 active。

## 问题 5：新增 L2 导出/导入及范围限定删除命令

优先级： P1

### 背景

当前 `!memory export` 只导出 L1 profiles。L2 可通过 KB UI 导入 JSON，但没有完整的命令式 export/import 和批量治理能力。

### 目标

让管理员可以迁移、备份、清理当前 scope 的 L2 episodes。

### 提议命令

```text
!memory export l2
!memory import l2 <json>
!memory delete --speaker <sender_id>
!memory delete --tag <tag>
!memory delete --before <timestamp>
!memory delete --status archived
```

### 导出字段

```json
{
  "id": "episode_id",
  "content": "...",
  "tags": ["..."],
  "importance": 2,
  "timestamp": "2026-05-15T00:00:00Z",
  "user_key": "...",
  "sender_id": "...",
  "sender_name": "...",
  "source": "agent",
  "status": "active",
  "superseded_by": ""
}
```

### 验收标准

- Export 只导出当前 `user_key` scope。
- Import 默认写入当前 scope，不允许导入覆盖其他 scope。
- 批量删除必须 scope-safe。
- 删除前返回 preview 或至少返回将删除数量。
- 批量删除写 audit log。

### 非目标

- 不实现跨 scope 全量备份。
- 不开放任意 raw metadata filter 给模型。

## 问题 6：新增记忆审计日志

优先级： P1

### 背景

长期记忆涉及误写、误删、隐私和治理。当前 delete / update 没有独立 audit 记录，排查困难。

### 目标

记录所有会改变 memory state 的操作。

### 需审计操作

- `remember`
- `update_profile`
- `forget`
- L2 导入
- L2 导出
- 批量删除
- 应用整合
- 归档/恢复

### 存储

Audit log 存 plugin storage，不进入 L2 vector DB。

### 提议命令

```text
!memory audit [page]
!memory audit export
```

### 审计字段

```json
{
  "audit_id": "...",
  "operation": "remember",
  "scope_key": "...",
  "user_key": "...",
  "sender_id": "...",
  "sender_name": "...",
  "target_type": "episode",
  "target_id": "...",
  "summary": "...",
  "timestamp": "2026-05-15T00:00:00Z",
  "query_id": 123
}
```

### 验收标准

- 单条删除和批量删除都有 audit。
- profile 更新记录 field / action / scope。
- audit list 支持分页。
- audit export 不泄漏其他 scope。

### 非目标

- 不做不可篡改日志。
- 不要求外部 SIEM 集成。

## 问题 7：公开已取代及已归档的记忆

优先级： P1

### 背景

supersede 机制已经存在，但管理员看不到旧记忆为什么不再优先召回，也不容易验证 correction 是否生效。

### 目标

增强可解释性和可调试性。

### 提议命令

```text
!memory show <episode_id>
!memory superseded [page]
!memory archived [page]
!memory restore <episode_id>
!memory archive <episode_id>
```

### 验收标准

- `!memory show` 显示 status、superseded_by、timestamp、tags、importance、sender。
- `!memory superseded` 能列出被替代的 episode。
- `!memory restore` 可以把 archived episode 恢复为 active。
- 所有 status 修改写 audit log。

### 非目标

- 不实现复杂合并 UI。

## 问题 8：新增整合预览及应用命令

优先级： P1

### 背景

当前只有 time decay，没有主动整合。长期运行后，L2 会积累重复、过期、被纠正的 episode。OpenClaw 的 dreaming 和 Hermes 的 post-turn sync 都说明长期记忆需要整理，但自动后台直接改写记忆风险较高。

### 目标

增加安全的、管理员可控的 memory consolidation 流程。

### 提议命令

```text
!memory consolidate preview
!memory consolidate run
```

### 推荐首版

第一版只做 preview-first，不默认后台自动执行。

Candidate selection:

- 早于配置的时间阈值，例如 7 天；
- 相同标签/高相似度重复项；
- 已被取代；
- 重要性低且很少被召回；
- 来自相同发言者/主题的大量情景记忆。

Preview output:

- 候选情景记忆 ID；
- 建议的摘要情景记忆；
- 建议的 L1 画像更新；
- 建议归档列表；
- 风险说明。

Apply output:

- 写入摘要情景记忆；
- 若已配置则更新 L1 画像；
- 归档所选旧情景记忆；
- 写入审计日志。

### 提议配置

```yaml
consolidation_enabled: false
consolidation_min_age_days: 7
consolidation_max_candidates: 20
consolidation_apply_profile_updates: false
```

### 验收标准

- 预览不修改记忆。
- 运行仅修改当前范围。
- 运行对每次画像更新/情景记忆归档/摘要写入均记录审计日志。
- 已归档情景记忆排除于默认召回。

### 非目标

- 不做后台 cron。
- 不默认自动整合。
- 不新增 L3 procedural memory。

## 问题 9：新增可选轮次后记忆候选提取

优先级： P1 / P2

### 背景

当前 memory 写入主要依赖模型主动调用 `remember` / `update_profile`。这可控，但容易漏记。直接自动写入又可能污染 memory。

### 目标

增加一个默认关闭的候选记忆提取流程，让管理员观察模型会建议记什么，再决定是否自动化。

### 提议行为

Post-turn extraction 生成 candidates：

- 候选 L1 画像更新
- 候选 L2 情景记忆
- 忽略原因

默认只记录候选，不写入正式 memory。

### 提议命令

```text
!memory candidates [page]
!memory candidate accept <candidate_id>
!memory candidate reject <candidate_id>
```

### 提议配置

```yaml
candidate_extraction_enabled: false
candidate_auto_apply: false
candidate_max_per_turn: 3
```

### 验收标准

- 默认关闭。
- 开启后不自动污染 L1/L2。
- accept 后走正常 `update_profile` / `remember` 路径，并写 audit log。
- reject 后候选可查。

### 非目标

- 不要求修改 LangBot core 增加 TurnCompleted event。
- 第一版可以基于现有 `NormalMessageResponded` 事件或命令触发。

## 问题 10：新增更丰富的记忆管理命令

优先级： P2

### 背景

OpenClaw / Hermes 的文件式 memory 透明性较强。LongTermMemory 不应改成文件主存储，但需要提供足够透明的管理入口。

### 目标

用命令增强替代直接编辑 Markdown 文件的透明性。

### 提议命令

```text
!memory show <episode_id>
!memory edit <episode_id>
!memory profile edit session
!memory profile edit speaker <sender_id>
!memory stats
!memory export all-current-scope
```

### 验收标准

- 管理员能查看和编辑 L1/L2。
- 所有 edit/delete/archive 操作写 audit。
- 不允许跨 scope 操作，除非未来单独设计全局管理员权限。

### 非目标

- 不做 Web UI 第一版。

## 问题 11：设计可选的全局发言者画像范围

优先级： P2，仅设计

### 背景

当前 L1 speaker profile 绑定在 session_key 下。这适合群聊隔离，但不支持“同一个用户跨多个群共享画像”。

### 目标

做设计预研，不急着实现。

### 问题

- 是否需要 `speaker_global` scope？
- 如何识别同一个用户在不同平台/群的身份？
- 默认是否关闭？
- 用户如何授权跨群共享？
- 与 `bot` L2 isolation 如何组合？
- 冲突时 session speaker profile 和 global speaker profile 谁优先？

### 验收标准

- 输出设计文档。
- 明确默认关闭。
- 明确隐私边界和迁移策略。

### 非目标

- 不在第一阶段实现。

## 建议实现顺序

1. 问题 1：写入策略。
2. 问题 2：健康检查。
3. 问题 4：生命周期状态。
4. 问题 6：审计日志。
5. 问题 5：L2 导出/导入/删除。
6. 问题 7：已取代/归档可见性。
7. 问题 3：混合召回及精确匹配回退。
8. 问题 8：整合预览/应用。
9. 问题 9：轮次后候选。
10. 问题 10/11：管理 UI 及全局画像设计。

## 暂不实施事项

- 不将记忆实现迁入 LangBot Core。
- 不将 LangBot SDK 变更作为前提。
- 第一阶段不在插件中新增主动目标。
- 暂不将程序性记忆作为一等层级。
- 默认不自动删除旧记忆。
- 不运行缺少预览或审计的后台记忆整合修改。
