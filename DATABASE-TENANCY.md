# 数据库及多租户数据所有权矩阵

## 基线与范围

基于 Fork 基线 `7ab4f1050`、已验收 Kafka v79 与调度 v23 的实际 SQLAlchemy ORM Metadata；动态导入全部 entity/persistence 模型并枚举表、主键和外键。本清单反映阶段4开始前的物理 schema，不将代码名推测成表，也不意味着全部访问路径已授权。

基线共 83 张 ORM 表。第4项新增 0082 配额锁表后为 84 张 ORM 表，普通租户 RLS 契约由 67 项增至 68 项（含由迁移创建而非 ORM 的 langbot_vectors），目录投影 2 项。Host运行历史、账户、实例目录发现等特定表有不同边界，不能笼统宣称所有记录都受Workspace RLS保护。

## 表、主键、读取与写入所有者

实体文件均相对于 `src/langbot/pkg/entity/persistence/`。所有者一栏是已查并按模块归类的主要应用服务/数据访问路径，不是所有 SQL 调用的穷举；跨模块读取必须通过相应 scope，不能直接依赖表名。

| 表 | 实体 | 主键 | scope / RLS分类 | 主要读写所有者 | 外键目标 |
| --- | --- | --- | --- | --- | --- |
| `agent_interaction` | `agent_interaction.AgentInteraction` | id | 非普通Workspace RLS契约：run_id, workspace_id | Runner 交互 / agent/runner/interaction_store.py | — |
| `agent_run` | `agent_run.AgentRun` | id | 非普通Workspace RLS契约：run_id, workspace_id | Runner 执行 / agent/runner/run_ledger_store.py、persistence/repositories/run_ledger.py | — |
| `agent_run_event` | `agent_run.AgentRunEvent` | id | 非普通Workspace RLS契约：run_id | Runner 执行 / agent/runner/run_ledger_store.py、persistence/repositories/run_ledger.py | — |
| `agent_runtime` | `agent_run.AgentRuntime` | id | 非普通Workspace RLS契约：实例/账户/派生标识 | Runner 执行 / agent/runner/run_ledger_store.py、persistence/repositories/run_ledger.py | — |
| `agents` | `agent.Agent` | uuid | Workspace RLS: workspace_uuid | Agent 定义 / api/http/service/agent.py | workspaces.uuid |
| `alert_deliveries` | `alert.AlertDelivery` | id | Workspace RLS: workspace_uuid | 告警模块 / api/http/service/monitoring.py 及告警服务 | workspaces.uuid |
| `alert_incidents` | `alert.AlertIncident` | id | Workspace RLS: workspace_uuid | 告警模块 / api/http/service/monitoring.py 及告警服务 | workspaces.uuid |
| `alert_settings` | `alert.AlertSetting` | workspace_uuid | Workspace RLS: workspace_uuid | 告警模块 / api/http/service/monitoring.py 及告警服务 | workspaces.uuid |
| `api_keys` | `apikey.ApiKey` | id | Workspace RLS: workspace_uuid | API key / api/http/service/apikey.py | users.uuid, workspaces.uuid |
| `artifact_publications` | `artifact_publication.ArtifactPublication` | workspace_uuid, producer_type, producer_id | Workspace RLS: workspace_uuid | Artifact 发布 / Artifact publication 服务 | workspaces.uuid |
| `artifact_references` | `artifact.ArtifactReference` | workspace_uuid, artifact_id, holder_type, holder_id | Workspace RLS: workspace_uuid | Artifact / artifact服务及文件持久化 | artifacts.id, artifacts.workspace_uuid, workspaces.uuid |
| `artifacts` | `artifact.Artifact` | id | Workspace RLS: workspace_uuid | Artifact / artifact服务及文件持久化 | content_objects.ref, content_objects.workspace_uuid, skill_versions.uuid, workspaces.uuid |
| `asr_models` | `model.ASRModel` | uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | model_providers.uuid, model_providers.workspace_uuid, workspaces.uuid |
| `assistant_conversations` | `assistant.AssistantConversation` | uuid | Workspace RLS: workspace_uuid | 助手会话 / api/http/service/assistant_records.py | users.uuid, workspaces.uuid |
| `assistant_turns` | `assistant.AssistantTurn` | uuid | Workspace RLS: workspace_uuid | 助手会话 / api/http/service/assistant_records.py | assistant_conversations.uuid, users.uuid, workspaces.uuid |
| `binary_storages` | `bstorage.BinaryStorage` | workspace_uuid, unique_key | Workspace RLS: workspace_uuid | 二进制存储 / persistence/mgr.py | workspaces.uuid |
| `bot_admins` | `bot.BotAdmin` | id | Workspace RLS: workspace_uuid | 平台Bot / api/http/service/bot.py、platform/botmgr.py | bots.uuid, bots.workspace_uuid, workspaces.uuid |
| `bots` | `bot.Bot` | uuid | Workspace RLS: workspace_uuid | 平台Bot / api/http/service/bot.py、platform/botmgr.py | workspaces.uuid |
| `codex_credentials` | `model.CodexCredential` | provider_uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | model_providers.uuid, model_providers.workspace_uuid |
| `content_aliases` | `content.ContentAlias` | workspace_uuid, key | Workspace RLS: workspace_uuid | 内容对象/别名 / content存储服务 | content_objects.ref, content_objects.workspace_uuid, workspaces.uuid |
| `content_objects` | `content.ContentObject` | ref | Workspace RLS: workspace_uuid | 内容对象/别名 / content存储服务 | workspaces.uuid |
| `directory_projection_inbox` | `cloud_directory.DirectoryProjectionInbox` | instance_uuid, event_uuid | Instance RLS: instance_uuid | Cloud目录投影 / cloud/directory_projection.py | — |
| `directory_projection_states` | `cloud_directory.DirectoryProjectionState` | instance_uuid | Instance RLS: instance_uuid | Cloud目录投影 / cloud/directory_projection.py | — |
| `embedding_models` | `model.EmbeddingModel` | uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | model_providers.uuid, model_providers.workspace_uuid, workspaces.uuid |
| `event_log` | `event_log.EventLog` | id | 非普通Workspace RLS契约：workspace_id, run_id | Runner事件 / agent/runner/event_log_store.py | — |
| `execution_lease_scopes` | `execution_lease.ExecutionLeaseScope` | owner_id, workspace_uuid | 非普通Workspace RLS契约：owner_id, workspace_uuid | Host租约 / persistence/repositories/run_ledger.py、persistence/heartbeat.py | — |
| `knowledge_base_chunks` | `rag.Chunk` | uuid | Workspace RLS: workspace_uuid | 知识库/文档/文本chunk / rag/knowledge/kbmgr.py、api/http/service/knowledge*.py | knowledge_base_files.uuid, knowledge_base_files.workspace_uuid, workspaces.uuid |
| `knowledge_base_files` | `rag.File` | uuid | Workspace RLS: workspace_uuid | 知识库/文档/文本chunk / rag/knowledge/kbmgr.py、api/http/service/knowledge*.py | artifacts.id, artifacts.workspace_uuid, knowledge_bases.uuid, knowledge_bases.workspace_uuid, workspaces.uuid |
| `knowledge_bases` | `rag.KnowledgeBase` | uuid | Workspace RLS: workspace_uuid | 知识库/文档/文本chunk / rag/knowledge/kbmgr.py、api/http/service/knowledge*.py | workspaces.uuid |
| `knowledge_documents` | `rag.KnowledgeDocument` | workspace_uuid, kb_id, document_id | Workspace RLS: workspace_uuid | 知识库/文档/文本chunk / rag/knowledge/kbmgr.py、api/http/service/knowledge*.py | knowledge_bases.uuid, knowledge_bases.workspace_uuid |
| `knowledge_file_versions` | `rag.KnowledgeFileVersion` | workspace_uuid, file_id, version | Workspace RLS: workspace_uuid | 知识库/文档/文本chunk / rag/knowledge/kbmgr.py、api/http/service/knowledge*.py | knowledge_base_files.uuid, knowledge_base_files.workspace_uuid |
| `knowledge_text_chunks` | `rag.KnowledgeTextChunk` | id | Workspace RLS: workspace_uuid | 知识库/文档/文本chunk / rag/knowledge/kbmgr.py、api/http/service/knowledge*.py | knowledge_documents.document_id, knowledge_documents.kb_id, knowledge_documents.workspace_uuid |
| `legacy_pipelines` | `pipeline.LegacyPipeline` | uuid | Workspace RLS: workspace_uuid | 旧Pipeline配置/执行记录 / api/http/service/pipeline.py、pipeline_run.py | workspaces.uuid |
| `llm_models` | `model.LLMModel` | uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | model_providers.uuid, model_providers.workspace_uuid, workspaces.uuid |
| `mcp_servers` | `mcp.MCPServer` | uuid | Workspace RLS: workspace_uuid | MCP资源 / api/http/service/mcp.py | workspaces.uuid |
| `metadata` | `metadata.Metadata` | key | 非普通Workspace RLS契约：实例/账户/派生标识 | 实例/Workspace元数据 / persistence/mgr.py、workspace_metadata.py | — |
| `model_providers` | `model.ModelProvider` | uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | workspaces.uuid |
| `monitoring_embedding_calls` | `monitoring.MonitoringEmbeddingCall` | id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `monitoring_errors` | `monitoring.MonitoringError` | id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `monitoring_feedback` | `monitoring.MonitoringFeedback` | id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `monitoring_llm_calls` | `monitoring.MonitoringLLMCall` | id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `monitoring_messages` | `monitoring.MonitoringMessage` | id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `monitoring_session_receipts` | `monitoring.MonitoringSessionReceipt` | workspace_uuid, bot_id, source_key | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | monitoring_sessions.bot_id, monitoring_sessions.session_id, monitoring_sessions.workspace_uuid, workspaces.uuid |
| `monitoring_sessions` | `monitoring.MonitoringSession` | workspace_uuid, bot_id, session_id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `monitoring_tool_calls` | `monitoring.MonitoringToolCall` | id | Workspace RLS: workspace_uuid | 监控 / api/http/service/monitoring.py、persistence/session_summary_writer.py、session_summary_reader.py | workspaces.uuid |
| `passkey_credentials` | `passkey.PasskeyCredential` | id | 非普通Workspace RLS契约：account_uuid | 账户凭据 / API认证服务 | users.uuid |
| `pipeline_deliveries` | `pipeline_delivery.PipelineDelivery` | workspace_uuid, instance_uuid, placement_generation, query_uuid | Workspace RLS: workspace_uuid | Kafka执行终态 / pipeline/queue/ledger.py | — |
| `pipeline_migration_snapshots` | `pipeline_migration.PipelineMigrationSnapshot` | uuid | Workspace RLS: workspace_uuid | 迁移快照 / api/http/service/pipeline_migration.py | legacy_pipelines.uuid, legacy_pipelines.workspace_uuid, workspaces.uuid |
| `pipeline_route_receipts` | `pipeline_route.PipelineRouteReceipt` | workspace_uuid, instance_uuid, placement_generation, query_uuid | Workspace RLS: workspace_uuid | Kafka入队路由 / pipeline/queue/route_ledger.py | — |
| `pipeline_run_records` | `pipeline.PipelineRunRecord` | uuid | Workspace RLS: workspace_uuid | 旧Pipeline配置/执行记录 / api/http/service/pipeline.py、pipeline_run.py | legacy_pipelines.uuid, legacy_pipelines.workspace_uuid, workspaces.uuid |
| `plugin_settings` | `plugin.PluginSetting` | workspace_uuid, plugin_author, plugin_name | Workspace RLS: workspace_uuid | 插件配置 / 插件服务 | workspaces.uuid |
| `rerank_models` | `model.RerankModel` | uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | model_providers.uuid, model_providers.workspace_uuid, workspaces.uuid |
| `resource_urls` | `resource_url.ResourceURL` | id | 非普通Workspace RLS契约：实例/账户/派生标识 | 资源URL / persistence/resource_urls.py | resource_urls.id |
| `runner_state` | `runner_state.RunnerState` | id | 非普通Workspace RLS契约：workspace_id | Runner状态 / agent/runner/persistent_state_store.py | — |
| `scheduled_task_dispatch_index` | `schedule.ScheduledTaskDispatchIndex` | task_uuid | 非普通Workspace RLS契约：workspace_uuid | 定时任务、运行、分发索引 / persistence/repositories/schedule.py、api/http/service/schedule.py | — |
| `scheduled_task_run_targets` | `schedule.ScheduledTaskRunTarget` | uuid | Workspace RLS: workspace_uuid | 定时任务、运行、分发索引 / persistence/repositories/schedule.py、api/http/service/schedule.py | scheduled_task_runs.uuid, workspaces.uuid |
| `scheduled_task_runs` | `schedule.ScheduledTaskRun` | uuid | Workspace RLS: workspace_uuid | 定时任务、运行、分发索引 / persistence/repositories/schedule.py、api/http/service/schedule.py | scheduled_tasks.uuid, workspaces.uuid |
| `scheduled_tasks` | `schedule.ScheduledTask` | uuid | Workspace RLS: workspace_uuid | 定时任务、运行、分发索引 / persistence/repositories/schedule.py、api/http/service/schedule.py | workspaces.uuid |
| `scheduled_workspace_counters` | `schedule.ScheduledWorkspaceCounter` | workspace_uuid | Workspace RLS: workspace_uuid | 定时任务、运行、分发索引 / persistence/repositories/schedule.py、api/http/service/schedule.py | workspaces.uuid |
| `session_push_webhooks` | `webhook.SessionPushWebhook` | uuid | Workspace RLS: workspace_uuid | Webhook、会话推送 / api/http/service/webhook.py、session_push.py | bots.uuid, bots.workspace_uuid, workspaces.uuid |
| `skill_registry` | `skill.SkillRegistry` | uuid | Workspace RLS: workspace_uuid | Skill清单/版本 / api/http/service/skill.py | workspaces.uuid |
| `skill_versions` | `skill.SkillVersion` | uuid | Workspace RLS: workspace_uuid | Skill清单/版本 / api/http/service/skill.py | content_objects.ref, content_objects.workspace_uuid, workspaces.uuid |
| `support_admin_temporary_sessions` | `support_admin.SupportAdminTemporarySession` | grant_jti_hash | Workspace RLS: workspace_uuid | 支持管理员会话 / cloud/support_admin.py | workspaces.uuid |
| `totp_credentials` | `totp.TotpCredential` | id | 非普通Workspace RLS契约：account_uuid | 账户2FA / api/http/service/totp.py | users.uuid |
| `totp_recovery_codes` | `totp.TotpRecoveryCode` | id | 非普通Workspace RLS契约：account_uuid | 账户2FA / api/http/service/totp.py | users.uuid |
| `transcript` | `transcript.Transcript` | id | 非普通Workspace RLS契约：workspace_id, run_id | Runner对话投影 / agent/runner/transcript_store.py | — |
| `tts_models` | `model.TTSModel` | uuid | Workspace RLS: workspace_uuid | 模型/供应商 / api/http/service/model.py、provider.py | model_providers.uuid, model_providers.workspace_uuid, workspaces.uuid |
| `users` | `user.User` | id | 非普通Workspace RLS契约：实例/账户/派生标识 | 账户 / api/http/service/user.py、workspace/identity.py | — |
| `webhooks` | `webhook.Webhook` | id | Workspace RLS: workspace_uuid | Webhook、会话推送 / api/http/service/webhook.py、session_push.py | workspaces.uuid |
| `workflow_execution_steps` | `workflow.WorkflowExecutionStep` | id | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workspaces.uuid |
| `workflow_executions` | `workflow.WorkflowExecution` | uuid | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workspaces.uuid |
| `workflow_memory` | `workflow.WorkflowMemory` | id | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workspaces.uuid |
| `workflow_table_rows` | `workflow.WorkflowTableRow` | uuid | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workflow_tables.uuid, workspaces.uuid |
| `workflow_tables` | `workflow.WorkflowTable` | uuid | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workspaces.uuid |
| `workflow_versions` | `workflow.WorkflowVersion` | uuid | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workflows.uuid, workspaces.uuid |
| `workflows` | `workflow.Workflow` | uuid | Workspace RLS: workspace_uuid | 工作流 / api/http/service/workflow.py、workflow_run.py、workflow_tables.py | workspaces.uuid |
| `workspace_execution_states` | `workspace.WorkspaceExecutionState` | workspace_uuid | Workspace RLS: workspace_uuid | Workspace生命周期、成员、投影、用量 / workspace/repository.py、service.py、collaboration.py、cloud/message_quota.py | workspaces.uuid |
| `workspace_invitations` | `workspace.WorkspaceInvitation` | uuid | Workspace RLS: workspace_uuid | Workspace生命周期、成员、投影、用量 / workspace/repository.py、service.py、collaboration.py、cloud/message_quota.py | users.uuid, workspaces.uuid |
| `workspace_memberships` | `workspace.WorkspaceMembership` | uuid | Workspace RLS: workspace_uuid | Workspace生命周期、成员、投影、用量 / workspace/repository.py、service.py、collaboration.py、cloud/message_quota.py | users.uuid, workspaces.uuid |
| `workspace_message_usage_daily` | `workspace.WorkspaceMessageUsageDaily` | workspace_uuid, usage_date | Workspace RLS: workspace_uuid | Workspace生命周期、成员、投影、用量 / workspace/repository.py、service.py、collaboration.py、cloud/message_quota.py | workspaces.uuid |
| `workspace_metadata` | `metadata.WorkspaceMetadata` | workspace_uuid, key | Workspace RLS: workspace_uuid | 实例/Workspace元数据 / persistence/mgr.py、workspace_metadata.py | workspaces.uuid |
| `workspace_resource_admissions` | `resource_admission.WorkspaceResourceAdmission` | workspace_uuid, bucket | Workspace RLS: workspace_uuid | 原子资源配额 / persistence/repositories/resource_admission.py | workspaces.uuid |
| `workspace_operation_logs` | `operation_log.WorkspaceOperationLog` | id | Workspace RLS: workspace_uuid | Workspace操作审计 / workspace/collaboration.py 等 | workspaces.uuid |
| `workspaces` | `workspace.Workspace` | uuid | Workspace RLS: uuid | Workspace生命周期、成员、投影、用量 / workspace/repository.py、service.py、collaboration.py、cloud/message_quota.py | users.uuid |
| `langbot_vectors` | 0013迁移 / persistence/pgvector.py | 见对应迁移 | Workspace RLS: workspace_uuid | PostgreSQL向量检索与持久化 | 见迁移定义 |

## 事务和信任传播

1. HTTP group controller 验证 RequestContext 并进入 `PersistenceManager.tenant_scope(workspace_uuid)`；普通业务 SQL 通过 tenant scope / tenant_uow；`TenantScopedAsyncSession` 限制事务和不受控 ORM/SQL 边界，PostgreSQL事务局部设置 `langbot.workspace_uuid`，RLS使用 USING+WITH CHECK。SQLite没有RLS，依赖显式 scope_statement、主键/外键、应用层过滤及真实测试。
2. Kafka信封从受信任 ExecutionContext 绑定 instance/workspace/generation/query UUID；路由和执行收据通过 tenant_uow 幂等持久化。Controller、Scheduler、Runner均在业务执行前检查 placement，脱离任务重新建立 scope，而非复制HTTP请求事务。
3. Cloud runtime PostgreSQL角色启动校验 `persistence/mgr.py` 中的权限、所有权、BYPASSRLS、表政策；账户发现、邀请、API key、instance目录投影、公共媒体使用显式发现 scope，不借普通租户scope跨界。
4. Host Runner事实表 `agent_run/event_log/transcript/runner_state/agent_interaction` 的列名是 workspace_id（部分允许NULL历史记录），`agent_run_event` 仅 run_id 关联；其独立store负责作用域与Host租约协调，当前不在普通Workspace RLS清单。全局恢复和调度发现依赖特定仓储边界，不能直接把这些表加入RLS列表并破坏恢复。此差异应明确保留为架构审计项，并验证用户/插件读取授权及删除范围，不能声称只凭数据库RLS隔离了这些历史表。

## 已发现的实际缺陷和改进优先级

- `workspace_limits.ensure_processor_capacity` 通过 get_pipelines/get_workflows 全量序列化后 len；create/copy pipeline、workflow、bot、knowledge 创建在单独 SQL 中插入。配额读取与插入非同事务，两个并发客户端可同时读到余量。Cloud共享pipeline/workflow额度尤需跨两个服务原子化。改为短事务中的租户级资源额度 guard + SQL COUNT + INSERT，不在该事务执行插件连接。
- Pipeline/Kafka、Scheduler现有行级账本及资源索引应继续复用；不将现有RLS、SQLite UoW、对象存储服务、pgvector等能力重复建设。备份与恢复验证仅在隔离临时库执行。
- 首项生产安全加固暂缓；第4项目标是数据所有权、事务正确性、配额、隔离和可恢复性，不修改用户指定暂缓的独立加固范围。


## 第4项实现后的边界

- 配额以实际资源表为源，不维护易漂移的计数器。0082 新增 `workspace_resource_admissions`；有限配额按 (workspace_uuid, bucket) 串行化。在 PostgreSQL 中用 UPSERT 后行锁，在 SQLite 中先获得写事务。Cloud 的 Pipeline/Workflow 共享 processors，OSS 保持独立的 pipelines/workflows 配额；bots、knowledge_bases 与 extensions 分别计数。
- extensions 是 MCPServer 与非 tombstone 的 PluginSetting 的总和。正式安装、新 MCP、恢复插件、遗留 OSS debug/初始化设置采用相同入库锁，已有安装升级无需新增槽位。删除或 tombstone 释放实际资源数，事务回滚不留下虚假用量。外部 Runtime、RAG 插件启动不在配额锁事务内。
- 按主键猜测其他租户的旧 Runner 记录不得仅凭 run_id 授权。用户及插件入口以可信 workspace 过滤父 Run、EventLog 和 RunEvent；RunEvent 通过父 Run 验证归属。Host 内部恢复仍保留全局扫描，其独立旧式库表并非普通租户 RLS。
- AssistantRecords.export 只返回调用者 Workspace 的数据，并要求 WORKSPACE_UPDATE；保留期清理显式按 workspace 过滤。监控导出、按批清理也以当前 workspace 约束。此项不是新增全租户永久删除或导出功能；实例级备份仍为受控管理员操作。
- Kafka 两个收据表带 tenant/instance/generation/query 复合主键和强制 RLS。当前不随工作区级联删除，不由监控历史保留期清理。只有在明确证明旧 Kafka 消息不能重放、消费者组与生产者已停止并且备份/审计允许时，才可另行设计归档或删除；不能仅因记录较旧或终态就删除以破坏幂等。running/routing/unknown 必须保留，unknown 需人工核实外部副作用，不自动重放。当前实现保守地保留所有收据，无自动清理 API；持续增长应监控容量，未来需专门的归档/重放窗口协议。
- 本阶段没有新建对象存储或向量库。沿用既有持久化与 PostgreSQL pgvector。没有真实业务数据或外部服务被连接。

## 部署、迁移与回滚

1. 停止写入并保存数据库备份、Kafka topic/offset 与应用版本信息；PostgreSQL 使用匹配服务端主要版本的 pg_dump/pg_restore，SQLite 在写入停稳后使用一致的数据库备份，不单独复制活动 WAL 中的主文件。备份限定授权管理员存取。
2. 用项目正式 release migration 路径从 0081 升至 0082，检查迁移版本和 guard 表强制 RLS，验证实际 runtime 非超级用户、无 BYPASSRLS。先在独立数据库复原并执行多租户测试，再切换。不要把 runtime 角色提升为管理员以修复权限问题。
3. 回滚应用代码前暂停各实例写入、停止队列生产与消费，完成或标记未决执行；保留收据与 Kafka offsets。0082 表只是锁锚而非用量数据源；回退旧代码会重新暴露旧的非原子配额行为，不可与新实例混跑，也不建议主动 drop guard 表。若必须回退数据库，先保存新版本备份，依据正式迁移或恢复程序处理，避免重放未确认副作用。
4. 已实测 PostgreSQL 17.12 + pgvector 0.8.0，正式迁移到 0082、两个实际非超级用户 runtime manager 同租户竞争/异租户独立、跨租户 RLS 拒绝、事务回滚/删除释放、实际 pg_dump/pg_restore、遗留 Runner scope；另用真实数据库验证插件/恢复/MCP 三方竞争。SQLite 实测配额、插件 debug、监控与助手记录保留边界。尚未做最终全量验收；没有对真实生产库、外部 S3 或集群部署作可用性声明。
