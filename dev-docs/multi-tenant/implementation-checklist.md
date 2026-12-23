# 多租户实现清单

> 状态解读，2026-09-05：本清单保留原始多租户实现及启用证据。该内核现在也存在于 `dev/4.11.x`；下方分支名称为历史工作流标签。SDK 安装 worker 重启协调已在 `runtime/plugin/restart_coordinator.py` 实现，所检查工作区中的针对性测试已通过。未勾选的生产门槛不一定意味着其代码不存在。生产故障注入、出站访问、硬存储配额、感知代次的业务事务/发件箱门槛仍是独立事项。见[当前 4.11 状态](../agent-runner-pluginization/STATUS.md)和 [Cloud 启用门槛](./cloud-v2-pending-verification.md)。

此清单将 Workspace 架构转化为实现和验证门槛。
精确命令及观测结果记录在[验证报告](./verification-report.md)中。

## 范围保护

- [x] LangBot 使用 feat/multi-tenants 分支。
- [x] langbot-plugin-sdk 使用 feat/multi-tenants 分支。
- [x] langbot-space 实现全新 Cloud v2 模块化单体控制面，不扩展旧版每账号 Pod 拓扑；Cloud v2 禁用时旧 Pod UI 仍可用，v2 视图只显示保留的 Pod。
- [x] 两个仓库中的无关未跟踪文件均未触碰。
- [x] 开源版启动不能通过 edition 标志或未签名配置启用 SaaS 多 Workspace。

## SaaS 启用门槛

这些条目有意保留为未完成。部分需要额外的 Core 事务/切换原语，另一些需要闭源控制面或部署。
功能分支交付 Core 隔离内核，而非闭源 SaaS 产品或生产 Cloud v2 部署。
本文件后续勾选的实现条目不能替代这些门槛。

- [x] 闭源控制面拥有全局 Account、Workspace、Membership 和 Invitation 目录。
- [ ] 闭源控制面的执行所有权模块为投影 Workspace 签发单调递增代次与所有者租约。
- [x] Core 在闭源引导可以注入 `CloudWorkspacePolicy` 前验证签名的 `InstanceManifest`。
- [ ] 租户数据库写入持有感知代次的共享事务栅栏直至提交，执行所有者切换则获取独占栅栏。
- [ ] 业务写入及非事务副作用使用带代次标记的发件箱或等价发布栅栏。
- [ ] 持久对象引用通过稳定已发布键或显式原子键/引用迁移，在执行代次变更后仍有效。
- [ ] SaaS Runtime 池对 Webhook、服务商、MCP 服务器及所有租户可配置的出站 URL 强制实施租户安全出站访问和 SSRF 控制。
- [ ] 权益检查、用量聚合及订阅生命周期在闭源控制面实现；生产启用仍要求在加锁的履约事务中绑定服务商回调金额/币种/会话/过期时间。
- [ ] 账号注册在持久化 Account 及个人 Workspace 的同时保存 `new_api.provision_account` 发件箱条目，由进程内协调器在提交后幂等配置 New API。
- [ ] EPay 与 Stripe 回调在权益履约前将服务商身份、金额、币种、渠道/会话、付款状态及过期时间绑定到已锁定订单。
- [ ] OAuth 状态及目录投影使用适合水平扩展 SaaS 服务的原子共享存储。
- [ ] 独立于旧版 Space 部署方案设计、验证全新的 Cloud v2 部署。
- [ ] Plugin Runtime 共享配置在缺少委派 cgroup v2 CPU、内存加 swap 及 PID 限制时拒绝运行，全部在真实 Linux 容器中验证；生产租户安全出站仍未完成。
- [x] Plugin Runtime Supervisor 自动恢复意外退出的已启用 worker，并采用有界的每安装退避。
- [ ] 抖动、全局重启并发限制及 Runtime 级熔断器防止系统性故障引发跨租户重启风暴。
- [ ] 在具备经过认证的 Runtime 接管或所有者租约/栅栏之前，M0 部署共同滚动更新 Core 与 Plugin Runtime，禁止独立的仅 Core 发布。
- [ ] 插件安装数据拥有由运营方控制的硬盘配额提供方，可原子拒绝超限写入；目录扫描不被视作强制执行。
- [ ] Box 部署提供由运营方控制的配额提供方，证明 Workspace、Skill、root、tmp 和 home 存储的硬性字节及 inode 限制。
- [ ] Core 与 Box Runtime 挂载同一持久卷，并在启动及重连期间通过认证的标记挑战。
- [ ] 生产配置独立 migrator/runtime 凭据，以一次性 Job 运行已实现的同主机/端口/数据库发布命令，并测试编排重试、备份和回滚流程。
- [ ] 生产 PostgreSQL 使用专用集群/端点，或经过测试的 HBA/代理策略证明集群范围 Runtime 凭据只能连接目标业务数据库。
- [ ] 任何未来的直连 migrator/连接池 runtime 端点拆分，仅在具备 migrator 所有、Runtime 只读且 Runtime 角色无法伪造的数据库集群身份时允许。
- [ ] 旧版 pgvector 迁移失败及重试的集成路径证明精确恢复源表 RLS/FORCE；非超级用户、非 `BYPASSRLS` 的成功路径已在下方覆盖。
- [ ] 所有闭源控制面、部署及安全门槛通过后，才在 SaaS 启用多 Workspace。

## 1. 持久化基础

### 账号与目录

- [x] User 拥有稳定、唯一的账号 UUID 及显式状态。
- [x] 迁移期间现有邮箱与密码行为保持兼容。
- [x] Workspace 表代表实例本地租户。
- [x] WorkspaceMembership 的 Workspace 与 Account 组合唯一。
- [x] WorkspaceInvitation 仅存储 token 哈希，并支持过期、撤销及一次性接受。
- [x] WorkspaceExecutionState 存储代次、状态、来源及写栅栏。
- [x] OSS 初始化原子创建恰好一个 Workspace 和一个所有者成员资格。
- [x] OSS 拒绝第二个 Workspace，但允许多个成员。

### 迁移

- [x] Alembic 迁移升级 SQLite。
- [x] Alembic 迁移升级 PostgreSQL。
- [x] 现有的第一位用户成为默认 Workspace 所有者。
- [x] 现有租户资源回填默认 Workspace UUID。
- [x] SQLite 破坏性边界创建经过验证的、感知修订的备份，并在失败后原子恢复。
- [x] 迁移中断后可安全恢复。
- [x] 新安装及升级安装产生相同的租户内核 schema。
- [x] 首个 Cloud 发布将 migrator 和 runtime 会话固定至 `public`，且 `current_schemas(false)` 仅包含该业务 schema；拒绝 Runtime 角色/数据库的 `search_path` 覆盖。
- [x] Cloud 会话要求 `session_replication_role=origin`、`row_security=on` 和 `lo_compat_privileges=off`；拒绝所有适用于 Runtime 角色或当前业务数据库的持久 `pg_db_role_setting`。
- [x] 发布 migrator 向 Runtime 角色授予精确业务表 DML、`alembic_version` 只读访问及业务序列 `USAGE/SELECT`，没有 `WITH GRANT OPTION` 或非业务对象授权。
- [x] 每次 Cloud Runtime 启动在服务流量前重新验证登录角色、当前用户、schema、有效/直接 ACL、所有权、各方向成员关系、列 ACL、例程、扩展、外部对象、参数 ACL 及其他 schema 访问。
- [x] 业务数据库要求 `vector`，仅允许 `plpgsql`/`vector` 扩展，禁止 Runtime 拥有扩展，且不包含外部数据包装器、外部服务器或用户映射。
- [x] Runtime 角色及 `PUBLIC` 无显式例程或参数 ACL；Runtime 不拥有例程，不能有效执行任何 `SECURITY DEFINER` 例程，包括扩展所有的例程。
- [x] PostgreSQL 默认 `PUBLIC TEMP` 作为专用业务数据库 v1 兼容性例外记录并测试；migrator 从不直接向 Runtime 角色授予 `TEMP`。
- [x] 旧版 pgvector 迁移以非超级用户、非 `BYPASSRLS` 的源表所有者身份成功，并精确恢复混合的源表 RLS/FORCE 状态。
- [ ] SaaS 启用前旧版 pgvector 迁移仍需要显式失败和重试集成覆盖。

### 运行时事务强制实施

- [x] 每个租户 UoW 拥有一个任务、根事务、数据库绑定及事务局部作用域。
- [x] 所属 UoW 退出时，带作用域 Session 及每个捕获的绑定方法永久不可用。
- [x] 公开事务/session 控制、原始/文本 SQL、连接/绑定逃逸、嵌套事务、execution/loader 选项、外部绑定、活动结果、未获批准的函数/运算符/类型转换/类型、`INSERT FROM SELECT`、隐藏的 `ON CONFLICT` 及批值表达式、强制不加引号的标识符及自定义 AST/编译器节点均安全失败并使 UoW 仅可回滚。
- [x] ORM `SessionEvents` 在已注册回调收到同步 Session 或事务连接前失败；回滚清理无法执行已拒绝的监听器。
- [x] ORM flush、隐式 autoflush 和 commit 在编译前拒绝赋给映射属性的 SQL 表达式。
- [x] 租户关系加载使用预加载或显式异步 `refresh`；同步对象 session 访问和 `AsyncAttrs.awaitable_attrs` 不是受支持的租户 API。
- [x] UoW 保护被记录为可信 Core 的误用边界，而非进程内 Python 沙箱；映射元数据/编译器注册是可信的，插件仍在进程外，SQLAlchemy 升级必须重跑私有容器回归套件。

## 2. 认证与授权

### 身份

- [x] JWT sub 使用账号 UUID，并为旧版邮箱 token 提供有界兼容路径。
- [x] 已禁用或删除的账号无法认证。
- [x] 本地密码及 Space 关联账号流程支持多个本地 Account。
- [x] 默认在初始化后关闭公开注册。
- [x] 邀请注册无需 SMTP 即可工作。
- [x] 未知 Space OAuth subject 无法通过邮箱认领现有 Account；必须显式进行账号绑定的关联。

### 请求上下文

- [x] PrincipalContext 标识 Account、API Key 或可信 Runtime 主体。
- [x] WorkspaceContext 包含 Workspace、Membership、角色、权限及修订。
- [x] RequestContext 包含实例 UUID、Workspace 上下文、认证类型、请求 ID 及代次。
- [x] ExecutionContext 将 Workspace 及代次传播给运行时工作。
- [x] SaaS 风格请求从不回退到首个或最近 Workspace。
- [x] OSS 可在省略选择器时解析唯一 Workspace。
- [x] Workspace 选择器尚不存在时，账号 token 引导仅可列出已认证 Account 的活动成员资格。

### 固定 RBAC

- [x] owner、admin、developer、operator 和 viewer 权限与架构矩阵匹配。
- [x] 邀请无法授予 owner。
- [x] 最后一名 owner 无法被删除或降级。
- [x] 跨 Workspace 资源返回 404。
- [x] 同 Workspace 权限失败返回 403。

## 3. Workspace 与成员 API

- [x] GET /api/v1/workspaces 返回 OSS 单例 Workspace。
- [x] POST /api/v1/workspaces 在 OSS 中返回 edition_limit。
- [x] 当前 Workspace 端点返回已认证 Membership。
- [x] 成员列表受权限作用域限制。
- [x] 邀请创建、撤销、检查和接受均为原子操作。
- [x] 成员角色更新及移除强制执行 owner 规则。
- [x] 邀请 token 在请求体中传输，并从日志脱敏。
- [x] 相关 MCP 工具及仓库内技能使用相同契约更新。

## 4. 租户作用域持久化及服务

每种行类型必须具有非空 Workspace UUID、作用域索引、作用域唯一性及作用域 CRUD 测试。

- [x] 机器人及机器人管理员。
- [x] 旧版流水线及流水线运行记录。
- [x] 模型服务商。
- [x] LLM 模型。
- [x] Embedding 模型。
- [x] Rerank 模型。
- [x] 插件安装、设置及配置。
- [x] MCP 服务器及资源偏好。
- [x] 知识库、文件及块。
- [x] 向量集合及句柄。
- [x] 监控消息、调用、会话、错误、embedding 及反馈。
- [x] API 密钥及作用域。
- [x] Webhook 及公开路由解析。
- [x] 二进制存储和 Workspace 存储。
- [x] Workspace 元数据，与系统元数据分开。

### 服务及 API 规则

- [x] 每个租户 Service 接收 RequestContext 或显式 Workspace UUID。
- [x] 无租户 Service 将上下文 None 视作全局访问。
- [x] 所有适用的 get、list、create、update、delete、copy、export 及批量操作均限定作用域。
- [x] 父子引用使用同一 Workspace。
- [x] API Key 认证从密钥而非请求头推导 Workspace。
- [x] Webhook 及 Bot 公开路由从可信资源推导 Workspace。
- [x] 后台任务显式携带 Workspace 及代次。

## 5. 运行时隔离

### Core Runtime

- [x] RuntimeBot 携带 Workspace UUID 和执行代次（当前存于兼容字段 `placement_generation`）。
- [x] RuntimePipeline 携带 Workspace UUID 和执行代次（当前存于兼容字段 `placement_generation`）。
- [x] Query 和 Event 携带 Workspace UUID，但不将其作为授权来源。
- [x] 会话键包含 Workspace UUID、Bot UUID、launcher 类型及 launcher ID。
- [x] QueryPool 及管理器索引不能跨 Workspace 冲突。
- [x] Query 及聚合缓存键和锁包括 Workspace UUID。
- [x] Runtime 传输、缓存结果、对象操作及长生命周期任务在副作用边界重新验证 WorkspaceExecutionState 代次。
- [ ] 普通租户数据库写入在同一事务中持有代次栅栏直至提交；这仍是 SaaS 启用门槛。

### 插件

- [x] 插件安装及配置限定 Workspace 作用域。
- [x] Runtime 控制动作携带可信 Workspace 绑定与执行代次（传输兼容为 `placement_generation`）。
- [x] Plugin Runtime Supervisor 限定实例作用域，并有意服务多个 Workspace。
- [x] 每个插件进程恰好绑定一个 Workspace、安装、代次、修订及已验证制品摘要。
- [x] 相同摘要的插件代码可仅缓存一次，同时 worker 进程与可写数据保持隔离。
- [x] 相同摘要的插件依赖在 Runtime 所有的不可变环境中仅准备一次，并以只读方式挂载至每个隔离 worker；依赖失败在启动前暴露并按安装记录，不阻止其他期望状态恢复。
- [x] Host API 从连接、安装、可信 action 上下文推导 Workspace，而非插件输入。
- [x] 插件 get_bots、模型、工具、向量、RAG、配置及消息调用均限定作用域。
- [x] 插件 Workspace 存储不再使用所有者默认值。
- [x] 插件页面 API 检查 Membership 及安装所有权。
- [x] 本地插件启动使用绑定清单身份的短期、一次性注册能力。

### MCP、RAG 与 Box

- [x] MCP Runtime 键包含实例 UUID、Workspace UUID、执行代次及服务器 UUID。
- [x] 两个 Workspace 中的同名 MCP 服务器不共享会话。
- [x] Pipeline 不能引用另一 Workspace 的 MCP 资源。
- [x] RAG 集合名称及句柄由服务器推导并限定 Workspace 作用域。
- [x] 旧版全局向量迁移仅适用于本地 OSS 单例 Workspace。
- [x] 固定代次 OSS Runtime 的对象存储路径包含实例、Workspace 及执行代次。
- [x] 对象存储访问服务商或解析不透明键之前重新验证代次。
- [ ] Cloud 切换使用代次作用域的暂存区加稳定的已发布对象引用，而不是将暂存代次作为持久身份。
- [x] Box 持久及临时命名空间包含所需实例、Workspace 及代次作用域。
- [x] 同名 Box 会话及进程不能跨 Workspace 或执行代次冲突。
- [x] Box 中继及进程 I/O 拒绝或淘汰过时代次。
- [x] 不可信插件无法提供外部路径及特权挂载。
- [x] Cloud 附件 Host I/O 使用 query UUID 及无链接的 dirfd 操作，限制 inode 遍历。
- [x] Cloud Skill 包路径为 Runtime 所有、限定 Workspace 作用域的只读挂载；Python env/cache 保持租户可写。
- [x] Skill ZIP 预览/安装拒绝路径逃逸、链接、非普通文件、重复条目、超限压缩比、条目数量、单文件大小及总大小。
- [x] Cloud Box 代码路径及自动化测试要求启动或重连前通过认证的标记挑战。
- [x] Cloud Box 在具备 Workspace、Skill、临时存储及 inode 硬配额能力前就绪检查失败。

## 6. SDK 与协议

- [x] 公开 Query、Event、Session 和上下文实体携带向后兼容的 Workspace 数据。
- [x] Action RPC 请求模型在需要时携带可信 Workspace 绑定。
- [x] Action 枚举与调用者保持一致。
- [x] 旧插件继续反序列化兼容事件。
- [x] 插件不能通过 Host API 参数选择任意 Workspace。
- [x] Runtime 存储使用已绑定的 Workspace UUID。
- [x] SDK API 测试通过。
- [x] Runtime 测试通过。
- [x] Action 一致性脚本通过。

## 7. 前端

- [x] 引导之后，每个浏览器租户 API 请求均携带当前 Workspace 选择器。
- [x] OSS 自动选择唯一 Workspace。
- [x] OSS 不显示 Create Workspace 或产生误导的切换器。
- [x] Workspace 设置显示当前 Workspace 信息。
- [x] 成员页面列出角色及权限。
- [x] SMTP 不可用时，创建邀请显示一次性链接。
- [x] 接受邀请支持未登录用户流程。
- [x] 角色控件隐藏或禁用，与后端权限一致。
- [x] 切换账号清除过时 Workspace 查询缓存及本地状态。
- [x] 用户可见字符串支持 en_US、zh_Hans 和 ja_JP。

## 8. 自动化验证

### 持久化与授权

- [x] SQLite 全新安装。
- [x] SQLite 从多租户前 schema 升级，包括已验证的失败恢复。
- [x] PostgreSQL 全新安装。
- [x] PostgreSQL 从多租户前 schema 升级。
- [x] 所有固定角色具有权限矩阵正向及负向测试。
- [x] 并发接受邀请只创建一个 Membership。
- [x] 并发 owner 变更永不留下零个 owner。

### 跨租户隔离

- [x] 通过仅测试策略创建两个 Workspace。
- [x] 适用资源操作及父子引用具有跨 Workspace 负向覆盖。
- [x] 猜测资源 UUID 无法跨 Workspace。
- [x] API Key 无法跨 Workspace。
- [x] 插件不能枚举或调用另一 Workspace 资源。
- [x] 会话、缓存、锁、MCP、RAG、Box、存储及监控互不冲突。
- [x] 无显式 Workspace 和执行代次时，后台任务无法执行。

### 安全与撤销

- [x] Space 登录及绑定使用绑定用途、一次性不透明 OAuth state；拒绝调用者提供的 state。
- [x] OAuth 重定向仅信任服务器配置的 WebUI 或 Webhook 来源，绝不信任请求 `Host` 或 `Origin` 头。
- [x] 仪表板 WebSocket 对每条消息重新验证认证、Membership、资源、权限和代次。
- [x] 公开嵌入 WebSocket 对每条消息重新解析机器人可用性及执行绑定。
- [x] Runtime、存储、Plugin Runtime、MCP、RAG 和 Box 拒绝过时执行代次。
- [x] 未处理的 API 和 Webhook 失败返回通用错误及请求 ID，不返回异常文本。
- [x] 序列化配置或记录日志之前，对 URL 用户信息及敏感查询参数脱敏。

### 回归

- [x] LangBot 单元测试通过。
- [x] LangBot 集成测试通过。
- [x] 前端 lint 无错误完成，生产构建通过。
- [x] SDK 针对性测试及全部相关测试通过。
- [x] LangBot 锁定精确已推送 SDK 提交，跨仓库测试针对该修订通过。

## 9. 真实浏览器 E2E

- [x] 从干净的本地数据目录开始。
- [x] 第一位用户作为 owner 初始化单例 Workspace。
- [x] Owner 创建邀请链接。
- [x] 第二个未登录的浏览器身份接受邀请并注册。
- [x] owner、admin、developer、operator 和 viewer 的 UI 权限与后端强制实施一致。
- [x] 直接 API 调用不能绕过隐藏的控件。
- [x] 账号切换不暴露之前账号或 Workspace 的数据。
- [x] 刷新及新的浏览器标签页安全恢复正确 Workspace。
- [x] OSS 以 `edition_limit` 拒绝第二个 Workspace；同名及同标识符隔离通过仅测试多 Workspace 策略覆盖，因为 OSS 有意不提供多 Workspace 浏览器界面。
- [x] 过期、撤销、重复使用及邮箱不匹配的邀请均显示明确错误状态。

## 10. 完成证据

- [x] LangBot 及 SDK 分支引用记录在验证报告中。
- [x] Space 包含闭源适配器包和 Cloud v2 控制面、计费、迁移、Workspace UI 变更；无关的已有文件仍未加入暂存区。
- [x] SQLite 与 PostgreSQL 迁移输出均已捕获。
- [x] 测试命令及结果已记录。
- [x] 浏览器 E2E 操作及观测结果已记录。
- [x] 最终审计未发现剩余租户表、全局 Service 查询、所有者默认值或无限定作用域的 Runtime 键。
