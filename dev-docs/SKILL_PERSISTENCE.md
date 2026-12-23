# Skill 与持久内容存储

全新配置使用 `skills.persistence: database` 与 `storage.use: persistent`。
已有显式选择的 `skills.persistence` 和 `storage.use` 保持不变；
LoadConfig 为旧版缺失键填充 filesystem/local。
Box 专门以网络私有 Workspace 模式运行，不共享 Core/Box 目录。
使用协调一致的 Core SDK 与 Runtime 构建：已发布的软件包固定版本是独立于本源码树的制品。
SDK 能力缺失以及已连接 Runtime 的不兼容握手会停止启动。
普通 Runtime 不可用时保留 OSS 管理访问，但阻止实际非空的旧版导入。
已完成导入无须 Runtime 就绪。禁用 Box 仍允许只读 Skills 与管理。
升级步骤及回滚边界参见公开 Skills 指南。

HTTP、插件、机器人及工具生产者启动前，数据库仓库导入可访问的、有范围的文件系统发布。
`SkillStore.publication_inventory` 严格发现当前指针及保留版本，包括注册已删除的版本。
导出检查完整目录树及 manifest。
Workspace 数据库租约隔离并发导入器；每个版本及其检查点一起提交。
最终当前指针与完成状态一起提交，因而保留历史不会意外成为当前版本。
此窗口内必须停止旧写者；新导入器租约无法隔离旧版本。

导入保留源文件。`skills.migration.require_source` 及
`storage.migration.require_source` 将显式预期的旧卷设为必需。
没有记录的待处理来源或此预期时，新副本无法知道缺失卷是否曾有数据。
已完成数据库记录完全绕过源 I/O。
改变待处理来源、损坏字节或冲突的已有发布会中止启动，而非无声丢失数据。
本地范围资产保留其键；无范围媒体仅可由 OSS 单例领取。
显式 S3 存储不自动迁移。

## 权限及版本标识

`skill_registry` 在实例/Workspace/名称范围内选择当前版本。
`skill_versions` 保留其 manifest、公开元数据及 `content_ref`。
`content_objects` 拥有不可变字节或命名的 S3 定位器；
`content_aliases` 保留现有可变上传键，而不修改旧内容。
Workspace 复合外键防止跨租户引用，并防止删除仍被版本或别名引用的内容。

版本仍由 SDK 的 `sha256-tree-v1` 内容树摘要标识。
ZIP 字节摘要是独立的。
SDK 发布导出通过确定性 ZIP 头部保留文件字节及可执行位；恢复在发布只读目录树前验证 manifest、完整归档、路径、文件类型、大小及摘要。
数据库支持的归档限制为 64 MiB。
公开 JSON 元数据将 YAML 日期值规范化为字符串，而不改变软件包或其版本。

发布使用私有临时 SDK 存储，遵循现有 CRUD 及软件包验证规则。
租户事务执行注册表 CAS 并写入版本与内容。
失败更新或批次不会发布部分目录。
删除注册仍保留其版本，供获授权的固定版本运行使用。

## 读取与使用方

列表、普通元数据及软件包下载不构建文件系统缓存。
SkillManager 在请求/运行边界刷新数据库目录；活跃运行继续使用其固定版本。
数据库模式返回无路径元数据，直接从已验证归档读取资源，不物化持久的 `.database-cache` 树。
Runtime 缓存探测使用有范围的版本/manifest/大小/摘要元数据；仅在未命中时获取归档字节。
命中与未命中均保留部署及沙箱准入检查。

`GET /api/v1/skills/<name>/package?revision=<revision>` 返回 ZIP，以及其修订版及字节摘要响应头。
需要认证及 Workspace 资源读权限；仓库在读取内容前验证部署并解析 Workspace/名称/版本。
摘要或不透明内容引用不授予私有软件包访问权限。

同一服务注册为 `skill.package.get`，配置 `exposure: none`。
HTTP 客户端可使用已认证二进制端点。
现有 MCP、助手、插件及 Runner Skill 操作保留其当前权限；不向它们公布二进制软件包操作。
Host 可通过 [Runtime 制品缓存](BOX_ARTIFACT_CACHE.md) 准备固定版本发布，而不物化 Core 目录树。
原生脚本执行始终使用这些引用。
草稿注册从 Box 下载有界 ZIP，并通过相同租户 CAS 发布；
发布前验证失败、取消或基线过期均不能发布部分版本。保留原始沙箱草稿。

公开媒体保留现有匿名 HTTP 契约。
写入要求可信 Workspace 范围，并显式注册 `public_media`。
读取采用精确媒体键及 PostgreSQL 仅 SELECT 策略；公开范围清除 OSS 单例 Workspace 设置。
不能通过给私有字节使用媒体形态文件名来暴露它们。
范围限定上传别名继续通过 StorageMgr 验证其 Workspace 及部署。

## 从 lbctl 发布完整软件包

`POST /api/v1/skills/<skill_name>/package` 接收 multipart `file` 及必需的 `base_revision`。
`/package/preview` 使用相同字段，具有 Workspace 只读语义。
两者均通过 SDK 在一次性暂存区验证归档，包括内部 Skill 名称、可执行模式及二进制资源。
预览返回 `base_revision`、`proposed_revision`、新增/修改/删除路径、必需权限及 `can_publish`。
发布委托给已有 `import_skill_zip` 修订版 CAS，再返回已发布 Skill。CLI 通过 `skill.get` 验证结果修订版。

Application API 为账户/API 密钥主体注册 `skill.package.preview` 及 `skill.package.publish`。
预览要求 `resource.view`。发布还要求 `resource.manage`。两者均为 `exposure=none`。
使用方为已认证 CLI，面向模型的编写采用现有草稿工具。
Core 为 `lbctl skill push` 将这些 ID 添加到系统能力。
基线过期返回 HTTP 409，Skill 缺失返回 404，内部名称不匹配或归档无效返回 400。
预览使用一次性验证存储及只读 Workspace 操作。

## 后端变更与清理

内容默认使用数据库字节。命名 S3 后端在每个定位器中保留其端点、Bucket 及区域标识；凭据留在配置中。
改变默认后端影响新内容，不迁移历史。
历史配置必须保留原始名称、端点、Bucket 及区域标识。凭据可以轮换；更改后重启 Core。

数据库字节与其发布一起回滚。S3 写入使用唯一键；
事务完成门控仅移除某次尝试的未提交上传或去重失败方。
应用关闭时等待所拥有的清理任务并关闭共享服务商池。
已发布版本与旧别名内容按保守策略保留；本地媒体清理不会使这些持久内容过期。

进程崩溃可能遗留其事务从未提交的 S3 对象。
本阶段没有在线内容 GC。回收这些对象时，应停止所有写者、等待上传/事务结束，将配置后端拥有的 `content/<workspace>/` 键与主数据库中每个已提交定位器比较。
这要求所有 Workspace 的维护权限，而非经 RLS 过滤的 Workspace 会话。
确认前缀专属于该数据库；若其他数据库共享它，还须包含它们的完整引用集合。
仅删除超过运维宽限期且不存在于引用集合中的键。
不要对发布前缀使用仅按年龄的 S3 生命周期规则：保留版本可能永久有效。
保留每个被引用的内容行与每个已发布版本。
旧版导入与默认切换由 #3010 跟踪。Runtime 所有的缓存 GC 见上述制品缓存契约。
