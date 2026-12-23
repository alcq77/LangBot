# 共享运行时部署（`shared-runtime-v1` + `stateless-v1`）

此源码在 `manifest.yaml` 中声明 `execution.sharedRuntime: shared-runtime-v1` 与
`execution.componentModel: stateless-v1`。这只是源码声明：**未通过认证**，无签名归档包，
尚未在真实多工作区部署中验收。具体归档包仍需独立审查与验收运行。

共享运行时，一个 `FAQManagerPlugin` 对象为同一制品摘要的全部安装提供服务，
管理 Page、仪表盘 Page、`search_faq` 工具及 EventListener 均通过该单一对象访问数据。

## 每次调用

- 每次调用读取 `get_installation_binding()`，调用结束后绝不保留；它是确定应提供哪一安装条目的唯一授权依据。
- 每个入口（`get_entries`、`search`、`add_entry`、`update_entry`、`delete_entry`、`persist`，
  因此也包括每次 Page/Tool 调用）在进入时解析当前安装的状态，避免从其他安装的缓存回答请求。
- 插件没有配置声明，因此不会在共享对象中捕获任何租户配置。
- 管理页面通过 DOM 节点和元素属性（`textContent` / `value`）渲染条目文本，
  并通过 `addEventListener` 绑定控件；任何条目字段都不插入标记文本，
  因此保存的问题或答案无法在页面中添加属性或事件处理器。

## 按绑定标识保存、撤销时释放

- `_states` 以安装作用域 `<instance_uuid>:<workspace_uuid>:<installation_uuid>` 为键，
  保存该安装的 `entries` 列表及异步锁。有意从标记中排除 `runtime_revision`，
  确保工作进程升级后租户数据不会失去关联。
- `BasePlugin.on_installation_revoked(binding)` 仅移除该键，只操作进程局部状态，
  因为撤销期间没有可用的 Host API。
- 持久状态写入 `faq_entries:<instance>:<workspace>:<installation>`。
  Host 记录键（`[instance_uuid, workspace_uuid, owner_type, owner, key]`）并无安装维度，
  因此安装身份必须体现在插件自身的键中。否则同一工作区中两个安装将共享一条记录。
- 专属（无绑定）工作进程保留旧版 `faq_entries` 键及单个进程内列表，即原有行为。

## 已知限制

- `initialize()` 的作用域为进程且不做任何事：每个工作进程使用空配置运行一次，
  共享运行时尚无任何已知安装。
- 共享工作进程收到缺少可信安装绑定的调用时会抛出异常，而不会回退到无绑定键，
  因而该请求将被拒绝，不会提供共享条目。未携带安装绑定的路由不能在共享运行方式中工作。
- 不执行旧数据迁移：共享运行时不再读取已有共享 `faq_entries` 记录（每个安装从空状态开始）。
  专属工作进程继续按原样读取旧键。
- 传入 Page 响应的条目列表是实时缓存列表而非其副本，因此同一安装的并发写入可能在响应序列化过程中修改它。
- 每个安装的缓存大小不受限制，直至安装撤销；运行时在卸载、禁用、工作区移除和升级时撤销安装。
- 每个安装内部的撤销操作串行执行，但是可能与其他安装的调用并发；
  每个安装状态独立加锁，不共享跨安装的状态。

## 测试

`tests/test_installation_scoped_faq.py` 使用已安装 SDK 的 `bind_invocation`，
通过一个插件对象驱动两个不同的 `InstallationBinding`（实例和工作区相同，安装 UUID 不同），
并使用记录键结构与 LangBot 一致的合成 Host KV。测试断言：一个安装的数据写入永远不会出现在另一个安装的条目、
搜索结果、Page 或 Tool 输出中；新对象（“加载器重启”）会重新加载每个安装自己的记录；
撤销仅移除被撤销的绑定；专属无绑定工作进程保留旧键。

`tests/test_page_attribute_injection.py` 使用 `tests/page_dom_probe.js`（Node），
在记录 DOM 操作的环境中渲染 `components/pages/manager/index.html`，
问题为 `" onfocus="alert(1)" data-x="`，答案包含 `</textarea><img src=x onerror=...>`。
测试断言没有标记文本包含条目文本，对全部标记文本进行解析也不存在事件处理器属性，
且列表和编辑表单仍然通过元素属性展示条目（修复前编辑表单产生了 `onfocus` 属性）。
