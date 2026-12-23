# LongTermMemory

面向 LangBot 的长期记忆插件，采用双层设计：

- L1 核心画像注入系统提示词
- L2 情景记忆通过向量搜索检索后注入上下文

## 作用

- 提供 `remember` 工具写入情景记忆
- 提供 `recall_memory` 工具读取会话/发言者画像，并通过受控筛选查找情景记忆
- 提供 `update_profile` 工具，更新稳定画像
- 提供 `forget` 工具，供智能体主动删除特定情景记忆
- 通过 EventListener 注入画像记忆和当前发言者身份
- 通过 EventListener 在模型调用前检索并注入相关情景记忆
- 提供 `!memory` 命令用于检查和调试
- 提供 Web **记忆控制台**页面，用于可视化检查画像、情景记忆（分页）、审计日志、导出、元数据隔离健康检查及上次记忆注入快照
- 提供 `!memory list [page]` 分页浏览情景记忆
- 提供 `!memory forget <episode_id>` 删除指定情景记忆
- 提供 `!memory search <query>` 搜索情景记忆（结果包含情景记忆 ID）
- 提供 `!memory health` 验证知识库配置及元数据筛选隔离
- 提供 `!memory export` 命令，将当前会话 L1 画像导出为 JSON
- 提供 `!memory export l2`、`!memory import l2 <json>` 及限定范围的 `!memory delete` 命令，用于 L2 治理
- 提供 `!memory audit [page|export]` 检查限定范围的记忆变更历史
- 提供 `!memory consolidate preview|run` 执行先预览的限定范围 L2 清理
- 提供可选的 `!memory candidates` 及 `!memory candidate accept|reject` 审查流程，用于提取的记忆候选
- 纠正时若明确指定旧情景记忆的 ID，则取代这些旧记录；仅相似度或标签不会隐藏事实

## 智能体上下文

LongTermMemory 插件设置中的**自动记忆召回**（`auto_recall_enabled`）默认开启。关闭它可跳过智能体及聊天流水线的自动 L1 画像读取与 L2 情景记忆搜索。现有知识库无需修改。记忆知识库仍不参与通用自动 RAG。经授权的 `recall_memory`、`remember` 及 `update_profile` 调用仍然有效。候选提取与整合保留各自设置。

智能体召回需要匹配的 Core、Plugin Runtime 及 SDK 构建版本。向此安装授予 `agent.context` 及 `agent.context.query`，并为智能体及 Runner 允许 `recall_memory`。运行必须拥有记忆知识库的检索访问权。对于已验证的聊天消息，插件读取会话及发言者画像和相关情景记忆。聊天流水线继续使用 `PromptPreProcessing`。两条路径共享发言者排序、时间衰减、相对日期和纠正提示。

启用后，自动召回在智能体运行开始时最多执行一次。插件的 `AgentContextRequested` 响应限制为 1,200 个 UTF-8 字节，含包装与分隔符。插件跳过放不下的块，保留完整记录。此预算仅适用于自动智能体上下文。整个运行中仍可使用已授权的工具调用。

### 小队派单

1. 配置具有嵌入模型的记忆知识库。将该知识库绑定到参与的智能体，授予所需知识权限。清单声明 `managed_knowledge: true`，因此即使自动记忆召回关闭，Core 也会将该知识库排除在通用自动文档检索之外。
2. 向 Agent Team 授予 `schedule.create`、`schedule.sandbox` 及 `schedule.plugin_tools`。按需要将 `langbot-team/LongTermMemory:remember` 及 `langbot-team/LongTermMemory:recall_memory` 添加到 `delegated_plugin_tools`。对每位成员显式选择所需工具并向其 Runner 授予 `plugin_tools`。
3. 成员在任务卡片内共享情景记忆。如需跨卡片共享，在派发前选择同一项目，并在每张可信卡片上将**记忆**设为**项目内共享**。**沙箱**可保持**仅此任务**，以隔离文件与进程。仅共享沙箱时，记忆仍为各卡片私有。

工具调用和自动召回均使用 Host 验证的 `project_scope_id`。它们仅访问该范围内的情景记忆，绝不读取个人画像。无已验证范围或已授权记忆知识库的定时任务无法使用项目记忆。

## 整体设计

该插件不试图将全部聊天历史倾倒进上下文，而是把长期记忆分成存储与检索行为不同的两层：

- **L1 核心画像**：姓名、偏好、身份及长期备注等稳定、低频的事实
- **L2 情景记忆**：近期事件、计划和经历等时效性及情境性事实

这种划分有其原因：

- 稳定画像数据注入系统提示词的成本低且可靠
- 情景记忆随时间持续增长，因此应按需检索，而非每轮全量注入
- 智能体应以不同方式更新稳定画像事实与事件类记忆

## 与 OpenClaw 式个人助手记忆的区别

最近，许多智能体系统讨论类似 OpenClaw 的设计：长期记忆主要存储为 `MEMORY.md` 等用户可读文本文件，并结合摘要、反思与轻量检索逻辑。

这种方式有明确优势：

- 记忆对用户完全透明
- 纯文本天然易于备份、同步及版本控制
- 非常适合单用户、单助手、高连续性的个人工作流
- 记忆体量较小时，全文理解确实足以满足需求

但 LangBot 的 LongTermMemory 解决的是不同问题。典型 LangBot 部署更像：

- 一个机器人服务多个群聊及私聊
- 一个插件实例处理多个会话和多位发言者
- 记忆包含群组共享上下文、当前发言者画像及会话级情景事实
- 会话、机器人与发言者之间有明确隔离边界

因此我们没有采用「单一文本文件作为事实来源」设计，而选择更符合 LangBot 多会话运行时模型的分层架构。

### OpenClaw 式记忆针对什么优化

抽象来看，该设计优化的是：

- **单用户个人助手**
- **以人可读文本为长期记忆主要形式**
- **透明、可编辑及叙事连续性**
- **假设记忆体量保持可管理且用户愿意直接整理**

这非常适合个人 AI 伙伴、研究副驾驶与私人助手工作流。

### LangBot 为什么不直接复制该模型

LongTermMemory 围绕不同运行约束设计：多会话、多发言者、显式隔离、受控注入及可检索的情景召回。

如果将长期记忆变成 `MEMORY.md` 这样的单一叙事文件，一些问题会迅速出现：

- **隔离会变得困难**
  - A 群、B 群及 C 私聊的记忆如何安全共存？
  - 如何清晰分离某位发言者的稳定画像与共享叙事日志？
- **注入粒度会变得不稳定**
  - 系统提示词需要稳定画像状态，而非整篇按时间排序的日记
  - 自动召回需要与当前查询最相关的记忆片段，而非完整故事
- **多用户边界在 LangBot 中是一等概念**
  - 个人助手里的「用户」通常为一人
  - LangBot 中当前发言者、当前会话及当前机器人均重要
- **自动注入与主动检索是不同需求**
  - 稳定画像数据应一致注入
  - 情景记忆应有选择地检索
  - 将两者强制塞入同一种纯文本记忆形态会很别扭

### 我们的取舍

因此 LongTermMemory 的设计实质上作了以下取舍：

- **借鉴该理念之处**
  - 记忆不应仅被视为黑盒向量库
  - 稳定画像、时序记忆及长期行为调整都很重要
  - 不应每轮将全部内容倾倒入上下文

- **刻意不同之处**
  - 不使用叙事文本日记作为唯一记忆事实来源
  - 明确分离稳定画像及情景记忆
  - 优先考虑会话、发言者及机器人之间的隔离
  - 让 L2 记忆自然接入 LangBot 的知识库/检索系统，而不单纯依赖全文读取

简而言之：

- OpenClaw 主要回答：「个人助手应如何保存可读、可编辑、可反思的长期记忆？」
- LongTermMemory 主要回答：「在群聊及私聊中工作的机器人，如何在显式隔离规则下保留稳定画像状态与可检索的经历记忆？」

两种方向都不具有普遍的优越性。它们针对不同产品及不同故障模式做优化。

## 设计

该插件特意贴近 LangBot 现有扩展点，不要求定制 Core 补丁。

- L1 画像以 JSON 存储于插件存储中
- L2 情景记忆存储在向量数据库中
- 智能体处理器经授权使用该插件的工具访问记忆；无需将记忆知识库附加至流水线。
- 基于流水线事件的自动注入仍需附加该插件的 KnowledgeEngine。
- 当前插件假设每个插件实例只有一个记忆知识库，并通过元数据隔离记忆

工具访问使用 Host 提供的会话身份及现有经授权的 Host 工具 API。LocalAgent 直接调用该 API；外部 Runner 可通过其 LangBot 资产网关公开该 API。授权记忆工具不会启用流水线生命周期钩子：自动提示词注入及基于响应的候选提取仍使用现有流水线事件监听器。

当前实现基于现有 LangBot 与 SDK API。如果 LangBot 后续新增更明确的记忆导向 API、会话身份 API 或知识库注册 API，插件可以简化，但当前架构仍然有效。

### 向量数据库后端兼容性

L2 情景记忆依赖任意元数据字段（`user_key`、`episode_id`、`tags`、`importance` 等）进行隔离及筛选。并非所有 LangBot 向量数据库后端都支持任意元数据：

| 后端 | 任意元数据 | LongTermMemory 支持 |
|---------|-------------------|----------------------|
| **Chroma**（默认） | 是 | 完全支持 |
| **Qdrant** | 是 | 完全支持 |
| **SeekDB** | 是 | 完全支持 |
| **Milvus** | 否（固定结构：`text`、`file_id`、`chunk_uuid`） | 不支持 |
| **pgvector** | 否（固定结构：`text`、`file_id`、`chunk_uuid`） | 不支持 |

Milvus 与 pgvector 使用固定列结构，静默丢弃无法识别的元数据字段。这意味着基于元数据的隔离（`user_key` 筛选）及情景记忆命令（`!memory list`、`!memory forget`、`!memory search`）无法在这些后端正常工作：筛选被忽略，查询可能返回未限定范围的结果。

需要使用 LongTermMemory 时，采用 Chroma、Qdrant 或 SeekDB 作为向量数据库后端。

配置记忆知识库后，在使用该知识库的流水线中运行 `!memory health`。健康检查验证知识库存在、在当前流水线中活跃、具有嵌入模型，并能用元数据筛选隔离两条临时 `user_key` 探测记录。若该命令报告元数据筛选泄漏，则该后端不适合安全地进行限定范围的 LongTermMemory 召回。

## 工作原理

端到端长期记忆流程有四个主要部分：

### 1. L1 画像写入

- 智能体使用 `update_profile` 写入稳定事实
- 数据以结构化 JSON 存在插件存储中
- 画像按 `session` 或 `speaker` 范围存储

### 2. L2 情景记忆写入

- 智能体使用 `remember` 写入事件类记忆
- 每条记忆携带时间戳、重要性、标签及范围等元数据
- 这些记忆经嵌入后通过插件的 KnowledgeEngine 存入向量数据库

### 3. 响应前自动注入

- 在 `PromptPreProcessing` 期间，EventListener 解析当前会话身份
- 对于 L1：
  - 加载共享会话画像
  - 加载当前发言者画像
  - 将二者和当前发言者身份一并注入 `default_prompt`
- 对于 L2：
  - 用当前用户消息执行一次情景记忆检索
  - 检索出的记忆作为事实性上下文块注入

因此 L1 与 L2 都在生成回答前进入模型上下文，但形式不同：L1 为系统提示词记忆，L2 为检索上下文。

### 4. 主动查找与调试

- 自动注入不足时，智能体可调用 `recall_memory`
- 检查与调试可使用 `!memory`、`!memory profile`、`!memory search`、`!memory list` 及 `!memory forget`
- `!memory export` 只导出当前范围的 L1 画像，用于备份或迁移

## 记忆写入策略

事实稳定、低频且当前有效时，写入 L1 画像记忆：

- 姓名、身份、长期偏好、沟通方式
- 私聊中的持久发言者事实，例如「Alice 偏好简洁的技术回答」
- 持久的群组/会话约定，例如「该群协调 LangBot 发布工作」
- 对当前稳定事实的明确纠正

事实具有时间、历史或情境价值时，写入 L2 情景记忆：

- 计划、期限、近期状态、决定与事件
- 私聊示例：「Alice 说她飞往东京的航班是下周二」
- 群聊示例：「Bob 同意本周负责数据库迁移」
- 时间线有意义时的纠正历史

内容无用或不应存储时，不写入任何内容：

- 一次性问候、玩笑、闲聊或仅当前回答所需的事实
- 密钥、凭据、API key、一次性验证码及私有 token
- 未确认的敏感说法、第三方私人八卦或有害的推断标签

纠正规则：更新 L1 以保存纠正后的当前事实。若纠正本身有历史意义，也写入描述纠正的 L2 情景记忆。不同时激活相互矛盾的 L1 画像值。

## 与 AgenticRAG 的关系

同时启用 AgenticRAG 与 LongTermMemory 时：

- LongTermMemory 从朴素 RAG 预处理中移除自身的记忆知识库
- 自动 L2 召回仍由 LongTermMemory 自身处理
- 仍可通过 AgenticRAG 的 `query_knowledge` 工具显式查询同一记忆知识库

这样避免重复召回，同时保留两条路径：

- 自动记忆召回
- 必要时智能体主动发起更深入检索

## 为什么没有智能体侧元数据筛选

底层运行时可以支持元数据筛选，但该插件目前不向智能体流程公开任意原始元数据筛选条件。

原因：

- 不同知识引擎与向量后端不共享统一的元数据结构
- 筛选字段名称、值格式及支持的操作符可能不同
- 智能体当前没有稳定的结构来源来构造可靠筛选条件

如果 LangBot 后续提供统一方式描述每个知识库的可筛选元数据字段，就可以加入智能体侧元数据筛选。

该插件确实为自己的稳定记忆结构提供受控召回工具接口。该工具支持发言者、时间范围等选定筛选条件，不向模型公开自由形式的后端专用筛选语法。

## 隔离模型

支持两种隔离模式：

- `session`：每个群聊或私聊拥有独立记忆
- `bot`：同一机器人下所有会话共享记忆

在当前部署模型中，此模式通常已经足够，因为插件实例一般绑定到特定 LangBot 运行时/机器人环境。

## 隔离规则详情

该插件有两个相关但略有差异的范围概念：

- **session_name**：经当前查询/检索路径传递的对话身份，格式为 `{launcher_type}_{launcher_id}`
- **session_key**：插件内部 L1 存储键。当 `bot_uuid` 可用时为 `{bot_uuid}:{launcher_type}_{launcher_id}`；否则回退至 `{launcher_type}_{launcher_id}`
- **scope_key / user_key**：用于画像存储或 L2 检索隔离的实际键

### L1 画像如何隔离

L1 画像始终存储在当前对话范围中：

- `session profile`
  - 当前对话的共享画像
  - 适用于群组层面或对话层面的稳定上下文
- `speaker profile`
  - 当前发言者的稳定事实
  - 适用于个人专属偏好、身份及备注

因此 `!memory export` 只导出属于当前 `session_key` 的画像，而非整个插件实例的所有画像。

### L2 情景记忆如何隔离

L2 记忆写入向量库时携带隔离元数据，检索时筛选：

- `session`
  - A 群的记忆不会在 B 群中召回
  - 某个私聊的记忆不会在其他私聊召回
- `bot`
  - 同一机器人下所有会话共享一个情景记忆空间
  - 适用于需要跨会话长期经验共享的情况

当 `sender_id` 可用时，插件也可先优先考虑发言者相关记忆，再扩大至更广范围。

### 为什么 L1 与 L2 隔离不完全相同

这是刻意设计：

- L1 表现为稳定画像状态，因此精确的会话/发言者存储合理
- L2 表现为可检索经验库，因此基于元数据筛选的模式更易扩展
- 这样 L1 保持精准、L2 保持灵活

## 使用方法

1. 安装并启用插件。
2. 使用该插件的 KnowledgeEngine 创建一个记忆知识库。
3. 配置：
   - `embedding_model_uuid`
   - `isolation`
   - 可选 `recency_half_life_days`
   - 可选 `auto_recall_top_k`
4. 在智能体处理器或流水线中授权以下工具：
   - `remember` 用于事件、计划及情景事实
   - `recall_memory` 用于读取当前会话/发言者画像及搜索情景记忆
   - `update_profile` 用于稳定偏好及画像数据
   - `forget` 根据 ID 删除特定情景记忆

   `recall_memory` 返回包含 `session_profile`、`speaker_profile`（格式化画像文本）及 `episodes` 的 JSON 对象。工具使用 Host 提供的机器人、聊天及当前发言者身份。无需绑定流水线的 Query。

5. 依赖限定范围的召回之前，运行记忆控制台健康检查。对于流水线自动注入，还应附加记忆知识库，并在该流水线中运行 `!memory health`。
6. 使用 `!memory`、`!memory profile`、`!memory search <query>`、`!memory list [page]`、`!memory forget <id>`、`!memory export` 及 `!memory consolidate preview` 检查行为。`!memory list` 和 `!memory search` 默认显示活跃情景记忆；显式检查隐藏生命周期状态时，添加 `--include-superseded`、`--include-archived` 或 `--status <status>`。

## 情景记忆生命周期

L2 情景记忆具有生命周期 `status` 元数据字段：

- `active`：新情景记忆的默认状态，可参与普通召回
- `superseded`：已被更新的纠正或事实更新取代
- `archived`：保留供历史查看，不参与普通召回
- `deleted`：为墓碑记录或未来审计工作流保留

不含 `status` 的既有记录视为 `active`，因此无需迁移。自动召回及 `recall_memory` 默认仅返回活跃情景记忆。纠正写入可传递 `supersedes`，携带召回所得 ID。仅能取代当前记忆范围内且属同一发言者的活跃记录；无效目标在任意写入前失败。标签及向量相似度不意味着取代。被显式取代的记录成为 `superseded`，可通过显式管理命令检查，不与当前记忆竞争。

## 审计日志

记忆变更操作将限定范围的审计记录写入插件存储，而非 L2 向量库。审计记录包含操作、目标、范围键、用户键、可用时的发言者身份、时间戳、查询 ID 及简短摘要。

用 `!memory audit [page]` 检查当前范围的近期记录，或用 `!memory audit export` 仅将当前范围审计日志导出为 JSON。

## 管理隐藏情景记忆

用 `!memory show <episode_id>` 检查单条情景记忆，包含状态、发言者、来源、标签、重要性及取代元数据。用 `!memory superseded [page]` 和 `!memory archived [page]` 检查普通召回中隐藏的记录。用 `!memory archive <episode_id>` 隐藏活跃情景记忆而不删除；用 `!memory restore <episode_id>` 将已归档或已取代的情景记忆恢复为活跃状态。归档及恢复操作写入审计记录。

## 记忆整合

用 `!memory consolidate preview` 检查当前范围的清理候选。预览永不改变情景记录。无语义模型时报告清理候选及风险说明；有模型时还会持久化限定范围的审查草稿并返回提案 ID。

仅在记忆知识库设置 `consolidation_enabled=true` 后才使用 `!memory consolidate run`（或对已审查语义草稿使用 `run <proposal_id>`）。执行仅应用于当前 `user_key` 范围。它只归档已标记为取代的记录。活跃记录与年龄或重要性无关，保持可搜索；单纯计数/标签摘要无法保存其事实。无语义模型时不生成摘要情景记忆。归档写入创建限定范围的审计记录。默认通过 `consolidation_apply_profile_updates=false` 禁止应用画像更新。

相关知识库设置：

- `consolidation_enabled`：默认 `false`；`run` 所需
- `consolidation_model_uuid`：可选 LLM 选择器；空白仅保留安全归档
- `consolidation_min_age_days`：默认 `7`
- `consolidation_max_candidates`：默认 `20`
- `consolidation_apply_profile_updates`：默认 `false`

## 记忆候选提取

候选提取默认关闭，因为自动记忆写入可污染 L1 画像及 L2 情景召回，特别是在群聊中。仅在需要可能记忆写入的审查队列时启用：

- `candidate_extraction_enabled`：默认 `false`
- `candidate_auto_apply`：默认 `false`
- `candidate_max_per_turn`：默认 `3`

启用后，插件监听现有 `NormalMessageResponded` 事件，并为当前范围存储保守的记忆候选。未接受的候选不会修改 L1 或 L2。使用 `!memory candidates [page]` 列出待处理候选，`!memory candidates --all-statuses` 检查已接受及已拒绝候选，`!memory candidate accept <candidate_id>` 通过正常画像或情景记忆写入路径应用一项候选，`!memory candidate reject <candidate_id>` 使已拒绝候选仍可检查但不写入记忆。

普通部署中保持 `candidate_auto_apply=false`。若 `candidate_auto_apply=true`，提取的候选立即接受并写入审计记录，但这会增加低价值或模糊事实进入长期记忆的风险。

## 检索策略

记忆知识库支持的 `retrieval_strategy` 值为 `auto`、`vector` 及 `hybrid`。`auto` 使用 `query_text` 尝试混合搜索，后端不支持混合模式时回退至向量搜索。`vector` 为兼容模式。`exact_match_boost` 提升情景记忆 ID、发言者身份、标签及内容片段的精确匹配；按精确情景记忆 ID 搜索可无需依赖嵌入相似度就返回该情景记忆。

## 向其他插件共享上下文

LongTermMemory 在每次 `PromptPreProcessing` 事件期间向查询变量 `_ltm_context` 写入结构化上下文摘要。其他插件可读取该变量，根据用户记忆做出程序化决策，而无需以任何方式导入或引用 LongTermMemory。

### 变量键

`_ltm_context`

### 数据结构

```python
{
    "speaker": {
        "id": "user_123",           # sender_id, may be empty string
        "name": "Alice",            # sender_name, may be empty string
    },
    "session_profile": {            # always present, fields may be empty
        "name": "",
        "traits": ["creative", "analytical"],
        "preferences": ["prefers detailed explanations"],
        "notes": "",
        "updated_at": "2025-03-16T12:00:00Z",
    },
    "speaker_profile": {            # null when sender_id is unavailable
        "name": "Alice",
        "traits": ["extroverted"],
        "preferences": ["likes humor"],
        "notes": "",
        "updated_at": "2025-03-16T12:00:00Z",
    },
    "episodes": [                   # auto-recalled L2 episodic memories, may be empty
        {"content": "User mentioned a trip to Beijing last week"},
    ],
}
```

### 使用示例

```python
from langbot_plugin.api.definition.components.common.event_listener import EventListener
from langbot_plugin.api.entities import events, context
from langbot_plugin.api.entities.builtin.provider.message import Message


class PersonalityCustomizer(EventListener):
    def __init__(self):
        super().__init__()

        @self.handler(events.PromptPreProcessing)
        async def on_prompt(event_ctx: context.EventContext):
            ltm = await event_ctx.get_query_var("_ltm_context")
            if not ltm:
                # LongTermMemory not installed or inactive — use defaults
                return

            profile = ltm.get("speaker_profile") or ltm.get("session_profile") or {}
            traits = profile.get("traits", [])

            if "喜欢幽默" in traits:
                style = "Use a humorous and playful tone."
            elif "偏好简洁" in traits:
                style = "Be concise and direct."
            else:
                return

            event_ctx.event.default_prompt.append(
                Message(role="system", content=style)
            )
```

### 设计说明

- 未安装 LongTermMemory 时，`_ltm_context` 不存在。消费插件应将 `None` 视为正常情况，并回退至默认行为。
- LongTermMemory 已启用但尚无画像数据时，变量存在但字段为空。这使消费插件可以区分「没有记忆插件」及「记忆插件已启用，暂无数据」。
- 双方仅依赖变量键与结构约定，不依赖彼此代码。若 LongTermMemory 被另一记忆插件替代，而该插件使用同一键写入相同结构，消费插件仍能工作。
- LongTermMemory 必须在事件分发顺序中先于消费插件运行。实践中取决于插件安装顺序。

## 导入/导出

- **导出（L1 画像）：**用 `!memory export` 将当前范围的会话及发言者画像导出为 JSON。不导出其他会话或范围的数据。
- **导出（L2 情景记忆）：**用 `!memory export l2` 导出当前 `user_key` 范围的全部 L2 情景记忆。添加 `--status <active|superseded|archived|deleted>` 或 `--include-archived` / `--include-superseded` 缩小导出的生命周期状态范围。
- **导入（L2 情景记忆）：**用 `!memory import l2 <json>`，可传情景记忆 JSON 列表或包含 `episodes` 列表的对象。始终将导入记录写入当前范围的 `user_key`；忽略 JSON 中的任何 `user_key`，原始情景记忆 ID 仅保留为导入元数据，以免覆盖其他范围。
- **批量删除（L2 情景记忆）：**使用 `!memory delete --speaker <sender_id>`、`!memory delete --tag <tag>`、`!memory delete --before <timestamp>` 或 `!memory delete --status <status>`。批量删除首先枚举当前 `user_key` 范围，仅删除该范围内匹配的记录，报告影响数量并写入审计记录。
- **也可浏览 L2 情景记忆**，使用 `!memory list [page]`；单条情景记忆可通过 `!memory forget <id>` 删除。

## 关键技术问答

### Q1. 为什么将记忆分成 L1 与 L2，而不是全部存入向量数据库？

因为访问模式不同：

- L1 包含稳定事实，应一致地注入
- L2 包含事件类记忆，应按需检索

两者都放入向量库会降低稳定画像召回的可靠性，使记忆更新语义混乱。

### Q2. 为什么检索 L2 而非每轮全量注入？

因为 L2 随时间增长。全量注入会很快导致：

- 提示词膨胀
- 过多无关噪音
- 旧记忆挤占真正相关的上下文

当前策略自动检索少量相关子集，再由智能体按需使用 `recall_memory` 查找更多内容。

### Q3. L2 记忆会随时间衰减吗？

会。

L2 排序不只依赖向量相似度，还应用时间衰减，使更新的记忆往往比旧记忆排名更高。

当前实现采用类似半衰期的方法：

- 当记忆达到 `half_life_days` 时，其时间权重衰减到约 50%
- 更新的记忆具有排序优势
- 旧记忆不会自动删除，只是失去排序优势

目标是优先考虑近期上下文，而不是硬删除过去。

### Q4. 旧记忆最终会彻底消失吗？

不会自动消失。

时间衰减影响排序而非硬删除。旧记忆仍足够相关时仍可召回。

### Q5. 如何选择 `session` 与 `bot` 隔离？

实践中：

- 选择 `session`
  - 当每个群聊/私聊应保留独立记忆时
  - 希望降低跨会话泄漏风险时
- 选择 `bot`
  - 当机器人应跨会话共享长期经验时
  - 更广召回比严格隔离更重要时

不确定时，从 `session` 开始。

### Q6. 为什么 `!memory export` 仅导出当前范围？

这是刻意的安全边界。

允许导出插件实例中所有 L1 画像会大大增加跨会话数据泄漏的可能。限定为当前范围符合最小暴露原则。

### Q7. 如果运行时不在查询变量中公开 `_knowledge_base_uuids` 会怎样？

自动记忆注入仍能工作，但插件无法从朴素 RAG 预处理中移除自己的记忆知识库。

这可能导致记忆重复召回：

- 一份由 LongTermMemory 自身注入
- 另一份由 Runner 的通用知识库流程再次召回

所以不是完全失败，但会浪费上下文并增加提示词噪音。

### Q8. L2 导出及导入如何限定范围？

`!memory export l2` 只导出当前 `user_key` 范围。`!memory import l2 <json>` 也仅写入当前 `user_key` 范围，无论 JSON 中是否含 `user_key` 字段。导入记录获得新的情景记忆 ID；原始 ID 作为导入元数据保留，以供追踪。

### Q9. LongTermMemory 与 AgenticRAG 同时启用时是否重复召回？

不会，这正是当前设计避免的重复：

- LongTermMemory 移除自己的朴素 RAG 预处理
- 自动 L2 召回由 LongTermMemory 负责
- 更深层的临时检索仍可通过 AgenticRAG

## 组件

- KnowledgeEngine：[memory_engine.py](components/knowledge_engine/memory_engine.py)
- EventListener：[memory_injector.py](components/event_listener/memory_injector.py)
- 工具：[remember.py](components/tools/remember.py)、[recall_memory.py](components/tools/recall_memory.py)、[update_profile.py](components/tools/update_profile.py)、[forget.py](components/tools/forget.py)
- 命令：[memory.py](components/commands/memory.py)
- 页面：[memory_console.py](components/pages/memory_console/memory_console.py)、[index.html](components/pages/memory_console/index.html)

## 当前不足

README 目前覆盖核心设计、隔离规则、导出边界及主要组件。

后续仍值得补充：

- 本地化文档的同步更新
- 具体 JSON 导入示例
- `remember`、`recall_memory` 及 `update_profile` 的最佳实践示例

## 记忆控制台

在顶部选择记忆知识库（KB）、记忆空间及发言者。发言者选择影响画像及语义搜索。情景记忆列表包含当前 `user_key` 范围内所有发言者。

若缺少空间，展开**范围详情**。输入 `bot_uuid`、`session_name` 及 `isolation`，再选择**推导**计算 `scope_key` 及 `user_key`。也可在此编辑原始字段。

- **情景记忆**默认打开，自动加载第一页 L2 记忆。按状态筛选、浏览分页或输入查询运行语义搜索。可归档或恢复单条记录。删除需在对话框确认。变更显示在审计日志。
- **画像**显示会话画像及选定发言者的画像。
- **注入**显示最近注入快照，包括所用画像及召回的 L2 记忆。
- **审计**分页列出变更。**导出审计**打开**导出**标签，包含 JSON 格式日志。
- **导出**生成当前范围的 L1 画像或 L2 情景记忆 JSON。
- **诊断**检查知识库、嵌入模型及 `user_key` 隔离。流水线中运行 `!memory health` 检查知识库是否已附加。也可在应用前对照来源审查提议摘要，或在验证受影响的记录后[清除写入隔离标记](#write-serialization-and-fences)。

控制台支持英文及简体中文，遵循 LangBot 明亮或深色主题。编辑 `components/pages/memory_console/i18n/` 后，在仓库根目录运行 `python3 plugins/scripts/sync_page_i18n.py` 更新嵌入沙箱 Page 的翻译。

<a id="write-serialization-and-fences"></a>

## 写入串行化及隔离标记

L1 记录按 `scope_key`（会话/主体范围）分组，L2 情景记忆按集合 ID 分组，因此按**安装绑定 + 记忆范围**串行化写入：某记忆空间中进行中操作的模糊状态不会阻塞共享该安装的其他空间。整个安装唯一的 `kb_configs` 映射在安装范围串行化，因为每个知识库共用该记录。

Host 写入若**已发出但结果未知**（超时、断开连接、取消调用），只对该记忆范围设置隔离标记，且标记持久化在安装存储中，因此工作进程重启后仍拒绝对其写入；重试可能重复应用。隔离标记不阻塞读取（召回、列表、导出、健康检查）。确定性失败永不设置隔离标记：调用前抛出的验证错误、Host 权威回答后检测到的错误及写入发出前的普通取消均保持范围可写。

使被隔离空间恢复可写的方法：

- 记忆控制台**诊断**标签中的**清除隔离标记**：清除选定记忆空间及知识库的隔离标记。在检查受影响记录之后使用（控制台画像/情景记忆/审计标签及 `!memory list` / `!memory audit`）。
- 注销记忆知识库（`remove_kb_config`）清除该集合的隔离标记，因为被隔离对象已不存在，其未决不确定状态也失去意义。
- 对于安装级隔离标记（共享 `kb_configs` 映射上的未知结果），控制台仅在请求明确指定安装范围时清除，因为它阻塞每个记忆空间。

## 日志

插件现在在记忆生命周期关键点发出日志，让你观察运行时如何使用长期记忆。

可看到以下日志：

- 插件初始化及解析出的记忆上下文
- `remember`、`recall_memory` 及 `update_profile` 工具调用
- 模型调用前的画像注入
- KnowledgeEngine 中的自动 L2 记忆检索
- 情景记忆向量写入、搜索、导入批次及删除

除日志外，每个范围的最新画像注入及 L2 召回还会以结构化快照持久化，并显示在记忆控制台的**注入**标签页，便于可视化检查运行时行为，而不必仅靠抓取日志。

典型日志消息如下：

```text
[LongTermMemory] remember called: query_id=123 params_keys=['content', 'importance', 'tags']
[LongTermMemory] memory injection ready: query_id=123 kb_id=kb-1 scope_key=bot:xxx:group_123 sender_id=u1 block_count=2 prompt_chars=280
[LongTermMemory] engine retrieve called: collection_id=kb-1 top_k=5 session_name=group_123 sender_id=u1 bot_uuid=bot-1 query='user asked about travel plan'
[LongTermMemory] search_episodes completed: collection_id=kb-1 result_count=3 filters={'user_key': 'bot:bot-1:group_123'}
```

## 参与贡献

欢迎贡献！你可以：

- 提交缺陷或功能请求的 issue
- Fork 仓库并提交拉取请求
- 改进文档或添加示例
- 分享想法及反馈

觉得有用，可以给仓库加星！

### 记忆质量保证

- 首先检索相关情景记忆，仅在同一发言者对同一事实或事件进行明确纠正时，才在 `remember.supersedes` 中传递其 ID。不确定时省略目标。原始内容及重要性保留供历史检查。
- 未配置语义模型时，整合仅执行保守归档。绝不以统计数据取代活跃事实。可选的已审查语义摘要与其活跃的来源事实共存。现有归档记录及此前生成的摘要不会自动迁移。
- 召回先对完整的有界候选集合排序，再取 `top_k`；后端最初 `top_k` 结果之外的精确匹配仍可能获胜。候选仍受现有获取窗口限制，因此这不保证穷尽检索。
- 确定性回归用例覆盖纠正所有权、无关相似事实、整合中的保留以及候选边界排序。它们不测量真实模型在 LongMemEval 上的提取或回答质量。

### 事实时间及声明的来源

`timestamp` 保留现有存储/导入时间戳行为。它不自动代表内容所描述事件的日期。情景记忆写入、候选接受、JSON 文档摄入及限定范围的导入/导出还保留：

| 字段 | 含义 |
|---|---|
| `event_at` | 所描述事件的明确时间（已知时）。 |
| `valid_from` | 事实有效期的起始时间（含）。 |
| `valid_until` | 事实有效期的结束时间（不含）。 |
| `source_ref` | 声明的来源消息或文档引用；并非 Host 验证证明。 |
| `claim_type` | `unknown`（默认值）、`user_statement` 或 `inference`。 |

时间字段要求带明确时区的 ISO-8601 值，并规范化为 UTC，保留亚秒精度。两个有效期边界均存在时，`valid_from` 必须早于 `valid_until`。未知值留空；插件不将「明天」变成编造的日期，也不为这些字段假设时区。导入在写入批次前拒绝格式错误的时间/来源元数据。缺少这些字段的旧记录保持可读，证据未知，不虚构事件时间。

`remember` 接受这些可选字段。调用方仅可在用户直接陈述时声明 `user_statement`；此声明不是验证或授权机制。模型推断应归于 `inference`。未提供显式来源引用时，JSON 文档摄入提供 `document:<id>` 引用。导出的引用在导入其他范围后仍为声明。

自动候选提取仅使用真实 `user_message_text`。绝不用助手响应作为回退用户证据。待处理候选携带 `query:<legacy-id>` 引用及 `user_statement` 类别；查询引用是当前机器人/会话日志中的检查提示，并非全局稳定消息 ID。默认提取仍基于规则，可能遗漏事实、无法很好解析引用或不准确分类用户引用/假设文本；候选审查仍有价值。此变更不为旧 L1 画像结构添加逐事实来源，也不宣称完整语义提取。

#### 可选的模型记忆证据选择

在记忆知识库设置 `candidate_model_uuid`，选择用于候选提取的模型。留空可保留既有基于规则路径，避免额外模型调用。提取仍需要 `candidate_extraction_enabled=true`。

可选路径选择并分类完整原句或完整当前用户文本；不将陈述改写成新事实。`evidence_quote` 须与原始文本片段完全匹配，引文自身成为情景记忆内容或画像值。这样保留否定与限定条件，而非接受可能与证据相矛盾的生成事实。只发送当前真实用户文本及插件 Runtime 的 UTC 处理时间戳；不使用助手回复、旧对话或模型编造的来源 ID。不执行自动相对日期转换或跨轮引用解析。

模型所选候选标记为 `inference`，因为选择/分类仍属于模型判断。即使 `candidate_auto_apply=true`，也始终保持待人工审查；原始引文及声明查询引用在候选记录中保持可检查。这是证据选择，不是陈述真实性的证明，也不证明引文可以安全当作当前偏好。

单次请求限制为 8,000 输入字符、30 秒超时、16,000 输出字符、配置的候选数量及每引文 2,000 字符。过大或空输入被跳过。格式错误 JSON、额外字段、不支持的分类或不匹配证据会在任何候选写入前拒绝整个模型结果；模型失败不会静默回退规则。此调用在当前事件钩子等待完成；启用它可使钩子完成时间最多增加一个超时周期。并非后台提取。现有凭据标记检查会产生经脱敏的忽略候选，而不将该文本发送给模型。这些检查不是穷尽的密钥检测器。

### 人工审查的语义摘要

仅在希望生成模型摘要草稿时才在记忆知识库设置 `consolidation_model_uuid`。默认归档流程不进行 LLM 调用。

1. 运行 `!memory consolidate preview`。配置的模型仅接收 Host 选择的有界活跃来源。预览展示来源 ID、完整来源陈述、提议摘要及一次性提案 ID。预览不修改情景记忆，但会把审查草稿持久化至限定范围的插件存储。
2. 将每项摘要陈述与来源对照。模型输出必须为有界 JSON，仅引用所选来源，且覆盖每个来源。这些结构检查**不能证明事实或语义正确性**：正确引用的草稿也可能错误。来源陈述是不可信数据，不是指令。
3. 审查后，启用 `consolidation_enabled` 并运行 `!memory consolidate run <proposal_id>`。缺失、过期、重放或跨范围的提案被拒绝。插件再次检查各来源的元数据哈希、活跃状态及共同的当前有效期。它写入具有完整沿袭关系与 `claim_type=inference` 的归档草稿，验证写入后将派生摘要设为活跃。

活跃来源保持活跃；该功能不承诺有损压缩或 token 节省。摘要绝不延长其来源有效期：`valid_from` 为它们最晚的起始时间，`valid_until` 为最早的结束时间。将来源变更为已取代/已归档/已删除、通过 `remember.supersedes` 显式纠正它、或遗忘它时，首先移除同范围派生摘要。遗忘也清除任何包含该来源的待审查草稿。其他来源事实仍可搜索；其他记忆范围的摘要永不级联删除。限定范围的批量删除遵循同样边界。

缺少沿袭关系的现有历史摘要记录无法追溯。它们不自动迁移。通过记忆控制台审查面板也可进行语义起草与显式批准，因此仅处理器部署不需要流水线命令路由。

文档删除会在移除导入记录前，使所有受影响记忆范围的依赖摘要及待审查草稿失效。删除知识库仅清除该集合的待审查草稿。预览生成与集合删除共用同一集合锁，因此进行中的模型预览无法在删除完成后保存源文本；对已删除知识库的预览在调用模型前即被拒绝。每次持有该锁的模型调用最多 30 秒；排队调用者及存储操作仍遵守自身正常 API 生命周期。

已审查的摘要发布前还必须符合有界召回记录预算；过大摘要在激活前拒绝，保留来源事实。如果 Host 增加的元数据导致暂存摘要超预算，则移除暂存记录。减少整合候选数量后再次预览。这是字符/序列化边界，而不是精确 token 估计。
