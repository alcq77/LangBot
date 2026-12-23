# 模块化单体：运行时与基础模块边界

## 目标与实施范围

本轮保留 LangBot 的模块化单体、现有 Core / Runtime / Box 进程边界、HTTP API、插件 SDK 协议及配置格式。优先将三处大文件中的独立职责拆成可单独验证、无需初始化整个 Application 的模块；不以重写业务流程、增加微服务或零代码复用为目标。生产安全第1项仅作为规划记录，未在本轮实施独立加固。

基线为 Fork 提交 `7ab4f1050`，叠加汉化、Kafka 双通道、异步调度及数据库多租户四阶段已验收补丁。下图描述当前实际实现的单向依赖；虚线为数据查询关系，而非远程调用。

```mermaid
flowchart TD
    App["Application：组合根、任务装配与退出"] --> Maintenance["ResourceMaintenance：计时计划与单轮维护"]
    Maintenance --> Workspace["Workspace 服务：可信 placement"]
    Maintenance --> Repositories["各领域服务与仓储"]
    API["HTTP BotService：预览、配置校验"] --> Route["EventRoutePolicy：SDK 事件匹配与优先级"]
    Runtime["RuntimeBot / PlatformManager：适配器、交付与生命周期"] --> Route
    Runtime --> Queue["QueryPool / Kafka admission + execution"]
    Queue --> Ledger["租户执行与路由收据"]
    Handler["RuntimeConnectionHandler：SDK 协议适配与 RPC"] --> Context["action_context_policy：可信作用域与载荷过滤"]
    Handler --> Registry["InstallationRegistry：身份与绑定缓存"]
    Handler --> Settings["PluginSettingsRepository：租户设置"]
    Registry --> SettingsRow["plugin_settings"]
    Settings --> SettingsRow
    Settings --> Quota["resource_admission：共享扩展配额"]
    Context --> Workspace
    Context --> Scope["PersistenceManager.tenant_scope"]
    Handler --> ExecutionAPI["ExecutionAPI：已存在的操作授权与审计"]
    Repositories --> DB["SQLite / PostgreSQL"]
    Ledger --> DB
    SettingsRow --> DB
    Quota --> DB
    Scope --> DB
```

## 当前模块职责及数据所有权

| 模块（相对于 src/langbot/pkg/） | 输入及输出边界 | 数据所有权 / 依赖 | 保留调用接口 |
| --- | --- | --- | --- |
| `platform/event_routing.py` | SDK EBA 事件模型、匹配模式、过滤条件、优先级及诊断结果 | 无持久状态、仅依赖 SDK 事件与标准库；读取动态注册的事件类型，不缓存插件适配器新注册事件 | RuntimeBot 继承原路由帮助方法，botmgr 保留原 FILTER/虚拟字段常量出口；HTTP BotService 直接调用策略 |
| `core/resource_maintenance.py` | MaintenancePlan、到期任务集合、Workspace 执行绑定；独立 `run_once` 执行一个周期 | 配置解释及周期计时由该模块负责；实际删除/归档仍由监控、助手记录、工作流、调度、存储及操作日志等所有者处理；不直接跨 Workspace 删表 | Application.run 保留原 `resource-maintenance` 任务名及 Application 生命周期范围，原启动/等待/退出顺序不变 |
| `plugin/installation_registry.py` | 经验证的 InstallationBinding、安装身份 DTO；精确 revision/digest 匹配 | 每个 Runtime 连接各自持有绑定缓存；未命中才查询 plugin_settings，查询以 workspace_uuid + installation_uuid限定，legacy 查询不缓存 | RuntimeConnectionHandler 原注册/注销/存在检查及解析方法，`_installation_bindings` 仍作为 Runtime 运维兼容视图 |
| `plugin/settings_repository.py` | 可信 Workspace、作者/插件名称、已解析配额、配置字段；SDK 设置响应 | plugin_settings 数据访问；有限配额使用阶段4的 extension bucket、短事务、实际 COUNT、INSERT；更新和删除保持原顺序；读时配置类型转换不改数据库 | 原 handler 的设置初始化、读取、修改和清理行动；原 SDK 字段、空默认值与 binding 检验不变 |
| `plugin/action_context_policy.py` | 可信 ActionContext / InstallationBinding、部署模式、操作及载荷；执行上下文/已清理载荷 | 无缓存、无数据库直接读写。通过注入的 Workspace 服务检查 placement generation，进入事务外 tenant_scope，保留既有身份投影及资源归属 | handler 的 validate、legacy 检查、active scope、owner 与执行上下文包装方法，原审计/许可判断仍由既有 ExecutionAPI |
| `platform/botmgr.py` | Adapter 原始事件、可信 ExecutionContext、插件或 Workflow/Runner 交互 | 继续负责 Bot 生命周期、Adapter 实例索引、实际交付、命令调度和回调；沿用阶段2/3队列、会话顺序与租户并发预算 | RuntimeBot、PlatformManager、旧类级帮助方法、Adapter SDK 调用不变 |
| `core/app.py` | 启动已装配的服务、创建生命周期任务、等待和关闭 | Application 是组合根，不接管领域数据表；维护任务交给 ResourceMaintenance；其他已有服务边界保留 | Application.run/shutdown、运行时统计、配置解析和生命周期控制 |
| `plugin/handler.py` | Runtime 消息/流、SDK RPC、已认证绑定与应用执行操作 | 协议编排、事件/工具转发、错误响应；具体安装身份、设置访问、上下文策略交给三个独立模块。现有 ExecutionAPI、插件许可和审计模块继续负责实际授权 | Public RuntimeConnectionHandler 和历史 action registration、返回结构、调用方向不变 |

完整的物理表、主键、RLS 和所有者矩阵见 [DATABASE-TENANCY.md](DATABASE-TENANCY.md)；Kafka 运行边界见 [KAFKA-DEPLOYMENT.md](KAFKA-DEPLOYMENT.md)，调度边界见 [ASYNC-SCHEDULING.md](ASYNC-SCHEDULING.md)。

## 兼容性与事务限制

- 只移动或合并已有内部职责，保留公开 API、旧导入及操作/事件字段；不改变 SQLite 与 PostgreSQL 的数据库结构、Kafka 事件契约或配置格式。
- SQLite 没有数据库 RLS，数据访问仍须显式 Workspace SQL 谓词，并建立可信 scope；PostgreSQL 的实际租户 RLS 与非超级用户角色是附加数据库保障。不能以进入 scope 替代 SQLite 的 SQL 谓词。
- 插件权限的真实决策和审计仍在原 ExecutionAPI / authorization 配套模块，不新增授权能力；执行关联参数从业务载荷剥离后仍按既有方式单独验证。
- Runtime 的安装绑定缓存仍按连接持有，不改为进程全局缓存。已注册的同一绑定可在无需数据库依赖的情况下解析；失效、撤销、跨租户和 revision/digest 不匹配仍按原方式拒绝。已有缓存并无跨实例独立刷新保证，必须继续依赖既有 Core desired-state 注册/撤销流程。
- Runtime 连接和外部插件、模型调用不应被包含在长期数据库事务内。资源维护循环保持原按完成时间计算下一次到期、串行共享发现、每 Workspace 异常隔离及取消传播。

## 规模与验收

三处主要文件由 1,007 / 4,177 / 3,875 行调整为约 741 / 3,875 / 3,581 行。新增独立模块约 962 行；这不是以总行数减少为指标，而是把规则、数据所有权及调度周期从高耦合的入口拆出来，提供独立测试入口。现有对外行为由原测试继续约束，并添加直接策略、维护周期、安装身份、设置仓储及上下文测试。

切片测试已经逐步覆盖路由/预览、生命周期/配置、安装缓存、设置并发与配额、旧版 SDK、租户 scope 和事件 generation。综合最终验收另记固定版本、测试选择器、实际运行环境、结果和失败修复；不能使用切片统计替代整个系统验收。

## 后续边界（仅规划）

剩余协议处理器中仍有平台消息发送、模型调用、Runner 资源和 RAG action registration；RuntimeBot 仍有命令和 Workflow/Runner 交付编排。这些路径存在复杂的取消、流式上下文、执行租约与适配器 API 依赖，不强行迁移所有代码。应沿已存在的 ExecutionAPI / Command / Workflow 模块，按新功能需求继续抽取独立业务服务，先写合同测试，再小步迁移调用方。生产安全独立加固仍为暂缓项，不混入此次重构。
