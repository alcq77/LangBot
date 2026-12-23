# 工作区失败告警

用户指南：`docs/*/deploy/alerts.mdx`。本文记录内部契约。

## 显式启用

若未保存 `alert_settings` 记录，则所有环境的告警均关闭，包括多租户 Cloud（`AlertService.default_enabled`；
Cloud 曾在 4.11.8 中默认开启，在两天内发送约 2,300 封告警邮件后恢复默认关闭）。
已保存的记录始终优先。仪表盘读取 `GET /api/v1/alerts/summary`，
在失败卡片上提供“启用告警”快捷入口。

## 信号路径

- `MonitoringService.record_error` → 规则 `pipeline_failures`（主体：流水线）。
- `MonitoringService.record_llm_call(status='error')` → 规则 `model_failures`（主体：模型名称）。
- `RuntimeBot.run` 适配器任务：异常 → `bot_offline` 失败；每次启动或重启 → `bot_offline` 恢复。

生产者调用 `AlertService.observe_failure/observe_recovery`，它仅将事件入队（有界队列，满时丢弃）。
每个进程有一个工作任务（`workspace-alerts`）负责滑动窗口，
因此生产者不等待告警存储或投递，告警投递失败也不会产生新告警。

## 持久化与副本

`alert_settings`、`alert_incidents`、`alert_deliveries` 是租户表
（RLS、`TENANT_TABLE_COLUMNS`、迁移 `0047_workspace_alerts`）。
部分唯一索引确保每个 `(workspace_uuid, fingerprint)` 仅有一个已触发事件。
通过对 `notified_at` / `last_notified_at` / `resolved_notified_at` 进行比较并交换更新，按事件认领通知，
因此共享数据库的副本只通知一次。仅当工作区存在已触发事件时才扫描
（启动时通过 `list_active_execution_bindings` 发现），并非每次计时轮询都扫描。

## 电子邮件

`pkg/notification/email.EmailService` 读取顶层 `email` 节点（环境变量 `EMAIL__*`），并与邀请功能共用。
`LoadConfigStage` 移动旧版 `workspace.invitations.email` 节点，
将 `WORKSPACE__INVITATIONS__EMAIL__*` 映射为 `EMAIL__*`（新名称优先）。
Core 端限额为每工作区每天发送 50 封邮件。

## LangBot Space 官方渠道

使用账户自己的 Space OAuth 访问令牌调用 `POST {space.url}/api/v1/notifications/alert-email`，
每位已关联 Space 的所有者/管理员调用一次。请求体采用严格检查（未知字段 → 400），
其中不包含收件人、主题、正文或链接：

```json
{"instance_id": "", "workspace_uuid": "", "workspace_name": "≤64", "kind": "fired|reminder|resolved|test",
 "language": "en|zh", "idempotency_key": "[A-Za-z0-9:_-]{1,128}",
 "incidents": [{"rule": "pipeline_failures|model_failures|bot_offline", "subject_name": "≤64", "count": 0,
                "error_type": "≤64", "error_summary": "≤300", "opened_at": "RFC3339"}]}
```

Space 仅向令牌所属账户的地址发送邮件，以固定模板渲染，移除链接，并在 Redis 中执行配额
（每账户每天 20 封、每月 200 封；每工作区每天 20 封；测试每小时 3 次；全局 `ALERT_EMAIL_DAILY_BUDGET`），
执行 `email_preference_alerts` 退出订阅选择及 Resend 退信/投诉抑制列表。
响应：200（已发送或 `deduplicated`）、400、403（`alert_email_opted_out`、已抑制、账户不活跃）、
429（`scope`、`retry_after`）、502。Core 将 404 映射为 `space_endpoint_unavailable`，
因此 Core 版本比 Space 新时进行降级，而非失败。
多租户 Cloud 从不使用此渠道，而是通过平台配置的 `email` 节点发送。
