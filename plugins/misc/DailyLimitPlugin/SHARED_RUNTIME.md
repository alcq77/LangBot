# 共享运行时部署（`shared-runtime-v1` + `stateless-v1`）

本源码在 `manifest.yaml` 中声明 `execution.sharedRuntime: shared-runtime-v1` 与
`execution.componentModel: stateless-v1`。这仅是源码声明：**未认证**，没有签名归档，且尚未针对真实多 Workspace 部署通过验收。确切归档仍需独立审核及验收运行。

共享部署下，一个 `DailyLimitPlugin` 对象及每个声明组件各一个对象服务同一制品摘要的所有安装。安装附着为轻量上下文，不创建新的对象图。

## 每次调用

- 每一次调用读取 `self.get_config()`，共享对象不存储任何配置值、凭据或安装标识。调用配置只作为初始种子：在安装首次加载自身数据行时读取，此后由该安装保存的设置优先。
- 每次调用读取 `get_installation_binding()`，调用结束后绝不保留。它是决定提供哪个安装的数据的唯一权威来源。
- EventListener、Page 及 Tool 路径均在进入时解析发起调用的安装的状态，因此绝不会使用其他安装的缓存数据回答请求。
- 管理页面通过 DOM 节点、元素属性及监听器闭包（`textContent`、`value`、`addEventListener`）渲染会话 ID 及标签；不将会话字段插值到标记中，故存储的 ID 无法给页面添加属性或事件处理器。

## 每个绑定，撤销时释放

- `_states` 以安装范围 `<instance_uuid>:<workspace_uuid>:<installation_uuid>` 为键，保存该安装的 `settings`、`sessions` 及异步锁。
  刻意将 `runtime_revision` 排除在令牌之外，避免 worker 升级使租户数据成为孤立数据。
- `BasePlugin.on_installation_revoked(binding)` 精确删除该键。仅触及进程局部状态，因为撤销期间 Host API 不可用。
- 持久状态写入 `daily_limit_state:<instance>:<workspace>:<installation>`。
  Host 行键（`[instance_uuid, workspace_uuid, owner_type, owner, key]`）不含安装维度，因此安装标识须位于插件自身键内；否则同一 Workspace 中两个安装会共享一行。
- 专用（无绑定）worker 保持旧版 `daily_limit_state` 键及单一进程内状态，即保持原有行为。

## 并发与持久性

- 每次安装状态变更在对应安装异步锁内运行，由读取、修改、序列化及等待 Host 写入组成：EventListener 计数路径与管理页面的
  `update_settings`、`set_session_limit`、`reset_session`、`reset_all` 和 `delete_session` 均通过 `_transaction`。
  存储行整体覆盖，因此未加锁的写者可能提交并发写者已更新过的旧快照，两个 Host 写操作以不同于调用顺序完成时，将新状态回滚。`snapshot()` 在同一锁内读取。
- 如果变更或其写入失败，或调用取消，内存状态恢复到最后一次实际成功写入的快照，以避免内存及持久行偏离。
  计数路径有意不执行此回滚：已回复消息继续消耗额度，下一次成功写入重新持久化整个快照。
- `update_settings` 在替换设置前先验证打补丁后的副本，故拒绝某个值不会留下部分更新的设置字典。

## 已知限制

- `initialize()` 为进程级且不执行任何操作：每 worker 使用空配置运行一次，共享部署时发生在任何安装可知前。
- 首次加载安装时以调用配置为设置初始种子，之后由该安装存储行拥有设置（已有语义不变）。编辑已存在存储行的安装的插件配置，不覆盖存储值。
- 共享 worker 收到无可信安装绑定调用时抛出异常，而非回退至无绑定键，因而拒绝请求，而不是提供共享状态。
  不携带安装绑定的路由无法在共享部署下工作。
- 不执行旧版数据迁移：共享部署时不再读取既有共享 `daily_limit_state` 行（每个安装从配置种子开始）。专用 worker 保持读取旧版键。
- 每安装缓存的大小在撤销前无上限；运行时在卸载、禁用、Workspace 移除及升级时撤销。
- 撤销按安装串行执行，但可能与其他安装的调用重叠；每安装状态加锁，跨安装不共享状态。

## 测试

`tests/test_installation_scoped_daily_limit.py` 使用已安装 SDK 的 `bind_invocation`，在一个插件对象上通过模拟 Host KV（行键与 LangBot 一致）驱动两个不同的
`InstallationBinding`（同实例及 Workspace、不同安装 UUID）。
它断言一个安装的写入绝不会出现在另一个安装的快照中，新对象（“重启加载器”）重新加载各安装自身行，撤销仅丢弃被撤销绑定，且专用无绑定 worker 保留旧版键。

`tests/test_admin_write_serialization.py` 使用将 `SET_PLUGIN_STORAGE` 保持为待处理、按最新优先提交的模拟 Host。
它将一次管理写与运行时写重叠，并将同一安装的两次管理写重叠，断言持久行仍保留两次操作的效果（修复前旧快照最后提交并回滚了更新状态）。

`tests/test_page_session_id_injection.py` 使用 `tests/page_dom_probe.js`（Node）在记录操作的 DOM 中渲染
`components/pages/manage/index.html`，会话 ID 为 `x');alert(1);//`。
它断言无标记字符串携带该 ID，解析每个标记字符串均无事件处理器属性，且行中的重置/移除/限额控件仍用该精确 ID 调用 Page API。
