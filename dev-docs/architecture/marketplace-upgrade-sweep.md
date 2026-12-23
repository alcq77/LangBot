# 插件市场批量升级（运维人员）

多工作区（Cloud）实例在 WebUI 中仅提供按工作区升级插件的方式。
`plugin.marketplace_upgrade` 允许运维人员从运行中的 Core 内，
为每个工作区升级选定的市场插件（`src/langbot/pkg/plugin/marketplace_upgrade.py`）。

## 行为

- 默认禁用，除非 `plugin.marketplace_upgrade.plugins` 列出 `author/name` ID。
  环境变量示例：`PLUGIN__MARKETPLACE_UPGRADE__PLUGINS=langbot-team/LocalAgent,RockChinQ/WebSearch`。
- 共享插件运行时握手及期望状态重放完成后，等待 `start_delay_seconds`（默认 120 秒），
  每个进程运行一次。
- 从已配置的 Space 市场读取各插件的 `latest_version`，然后遍历
  `workspace_service.list_active_execution_bindings()`，同时处理 `concurrency` 个工作区（默认 2）。
  可选的 `workspaces` 列表将批量升级限制在指定的灰度工作区 UUID。
- 使用 `persistence_mgr.tenant_scope()` 和 `plugin_connector._prepare_workspace_context()` 进入各工作区，
  使用与 HTTP 请求相同的隔离屏障。过时的 `marketplace` 安装通过 `upgrade_plugin()` 升级，
  即 WebUI 使用的升级路径。
- 若升级至缺少 `spec.permissions` 的版本，安装将禁用直到成员确认。
  当 `confirm_permissions`（默认 true）启用时，批量升级将为所有处于**待确认状态**的指定安装
  调用 `auto_confirm_declared()`，同时启用它们。
  租户主动关闭的安装保留已确认快照，不处于待确认状态，仍保持禁用。
- 为缓解大型实例启动期间的 DNS 错误及阻塞式执行器饱和问题，升级和确认最多重试两次（5 秒、20 秒）。
  如果整个运行失败（例如启动期间获取市场版本失败），分别在 60、120、300 和 600 秒后重试。
- 运维主体为 `SUPPORT_ADMIN`，带有 `support_session_id=operator:marketplace-upgrade`，角色为所有者。
  逐安装记录失败，不中断批量升级。概要日志为 `Marketplace upgrade finished: {...}`。

重复运行是幂等的：已处于最新版本的安装只有在待确认时才会确认。

**配置持久化陷阱：** Core 会把环境变量覆盖值写回 `data/config.yaml`。
因此移除 `PLUGIN__MARKETPLACE_UPGRADE__*` 变量仍会保留上次配置值。
如需清空列表，把该变量设置为空字符串，例如使用 `PLUGIN__MARKETPLACE_UPGRADE__PLUGINS=` 关闭批量升级。
