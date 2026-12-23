# Artifact 服务

Artifact 引用标识 Workspace 中归账号所有的文件，以及归运行所有的附件或输出。服务是授权和生命周期边界；`ContentStore` 仍是不可变字节存储。ID 不赋予访问权限，永不暴露存储键、S3 定位信息或 Box 路径。

## 账号 API

面向账号的操作仅接受已认证账号及 API 密钥。每项操作检查 Workspace 执行栅栏、所需权限及精确所有主体，或者已发布运行输出的具名管理者。其他账号或密钥即使在同一 Workspace 中，也不能仅凭知道资产 ID 读取资产。未发布的运行资产使用下文单独的、由活动运行授权的 ExecutionAPI 路径。主体私有的 create/get/read/read_content/retain/release/delete 操作也在下文第 5 阶段边界支持已安装插件。Skill 来源创建及发布策略操作保留 `exposure=none`，插件仍不可用。

| Workspace 操作 | HTTP | 权限 |
| --- | --- | --- |
| `artifact.create` | `POST /api/v1/artifacts`（multipart `file`，可选 `ttl_seconds`） | `resource.manage` |
| `artifact.get` | `GET /api/v1/artifacts/{id}` | `resource.view` |
| `artifact.read` | `GET /api/v1/artifacts/{id}/content?max_bytes=10485760` | `resource.view` |
| `artifact.read_content` | `GET /api/v1/artifacts/{id}/read` | `resource.view` |
| `artifact.retain` | `POST /api/v1/artifacts/{id}/retain` | `resource.manage` |
| `artifact.release` | `POST /api/v1/artifacts/{id}/release` | `resource.manage` |
| `artifact.delete` | `DELETE /api/v1/artifacts/{id}` | `resource.manage` |
| `artifact.publication.get` | `GET /api/v1/artifacts/producers/{type}/{id}/publication` | `resource.view` |
| `artifact.publication.set` | 对发布 URL 发起 `PUT`，`{enabled: bool}` | `resource.view` + `resource.manage` |
| `artifact.publication.disable` | 对发布 URL 发起 `DELETE` | `resource.view` + `resource.manage` |

HTTP 和 MCP 执行相同 ApplicationAPI 操作及 Artifact 服务。HTTP 下载采用附件 disposition、`nosniff`、`private, no-store` 及摘要 ETag。原始下载返回完整有界对象：对象超过 `max_bytes` 时拒绝。结构化内容读取支持下文所述的文本及 PDF 范围。上传和来源读取限制为 10 MiB。字段验证诊断保留技术措辞；所属业务错误使用 Workspace 消息语言。

对于使用 SQLite 数据库作为后端的上传，Quart 仍按原方式处理 multipart 请求体。
Core 以 256 KiB 为块读取已完成的文件暂存流，在取得写入权限之前测量大小并计算 SHA-256。超过 2 MiB 的上传须等待本地写入槽位。Workspace 事务预留一个新的 BLOB，由 SQLite 工作线程从已回绕至起点的暂存流填充该 BLOB，再插入 Artifact 元数据。取消操作时先等待工作线程完成，再回滚事务。其他后端及不支持增量 BLOB 的 SQLite 构建版本继续沿用现有字节式路径。

MCP 工具为 `create_artifact`、`get_artifact`、`read_artifact`、`read_artifact_content`、`retain_artifact`、`release_artifact` 和 `delete_artifact`。创建接受严格 base64，并在解码之前限制编码长度；原始读取返回 base64 及元数据。固定版本的 Skill 资源使用下文所述的来源边界。

现有文件上传及 Runner `file_id` API 保留其契约。不接受现有存储键或运行句柄作为 Artifact ID。独立 `lbctl` 客户端可继续使用现有路由；此阶段没有 Artifact 命令。

`artifact.read_content` 接受 `mode`、`offset`、`max_chars`、`page_start` 和 `page_end`，并返回结构化内容元素。MCP `read_artifact_content` 将其映射为原生文本/图片/嵌入式 PDF 块，不将编码字节放入文本结果。两者使用与执行附件读取相同的授权读取器。

## Agent 附件读取

入站平台输入仅渲染文本标记及附件元数据，不受模型视觉支持情况影响。`InputMedia` 和 Host query 注册表保留原始组件；`prepare_input_files` 还在将事件内容替换为标记之前，注册仅存在于该内容中的媒体。Runner 描述符不包含内联字节、Host 路径或来源 URL。不引入预先下载。现有原始 `read_input_attachment` API 与新增结构化 `read_input_attachment_content` 操作共享冻结的 `input_attachments` 运行授权、插件安装身份及活动运行检查。

首次获授权的平台附件读取通过共享服务创建运行所有的 Artifact。只有 Host 当前输入注册表可以解析 `att-N` 引用；知道另一资产 ID 不构成授权。运行所有的输入不会变成账号所有或公开可访问。Agent 调试最多接受 20 个不同的 `artifact_ids`：执行前使用原始 RequestContext 检查元数据，并将获授权集合及上下文存入仅 Host 可见的 Query 字段。运行台账启动后，Host 将这些获授权资产原子绑定到该精确运行。后续读取要求同时存在该绑定及有效台账租约；结束时释放引用，崩溃运行在租约过期时失去保护。合成事件 actor 无法选择资产所有者。独立的 Workspace 管理助手仍仅接受文本/审批轮次。

结构化读取使用 `auto`、`text`、`native` 或 `pages`，从零开始的文本 `offset`、`max_chars`（默认 8192，最大 16384），以及从一开始的 PDF `page_start`/`page_end`（最多十页）。结果标识截断及续读偏移/页码。Auto 模式返回结构化图片及 UTF-8 文本，并提取 PDF 文本。PDF 文本明确不含图片、布局及 OCR。Native 模式为支持的服务商返回结构化图片/PDF 内容；不支持的模型显式失败。Pages 模式目前明确失败，而不是暗示已进行页面渲染。原始字节及结构化内容仅在来源授权后返回；元数据和保留的历史不包含 base64 负载。

## Runner 输出文件

`RunnerBoxService.export_files` 将每个选中的沙箱文件存储为临时 `run_output` Artifact。完整批次在接受句柄或移除沙箱来源之前，通过一次租户事务注册。注册失败时保留来源及先前已接受的句柄。接受后来源清理失败，返回带已接受 ID 的警告；不得造成重复投递。

公开的 `BoxFile.id` 保持为现有 UUID 运行句柄。其元数据额外包含 `artifact_id`、`mime_type`、`digest`、`lifecycle` 和 `expires_at`，不含内联字节。`execution.read_run_file` 通过该运行的导出注册表解析句柄，并使用共享读取器返回有界结构化内容。之前提交过的文件在原始运行活动期间仍可读取，但不能再次提交。平台回复通过 ArtifactService 解析已注册字节；Core 与 Runtime 无需共享文件根目录。

`execution.commit_run_files` 根据原始活动运行及显式生产者发布策略验证整个批次。`artifact.publication.set` 仅将经过认证的账号或具名 Workspace API 密钥记录为接收者；通用生产者配置与 Runner 参数均不能选择管理者。策略归自身所有，新建/复制的生产者没有该策略，且禁用时保留其所有者。其修订在运行开始时冻结于仅 Host 可见的 Query 状态中。Commit 加锁并重新验证启用的策略、生产者存在性、当前活动账号/成员资格权限或 API 密钥状态/过期时间/作用域。全局/旧版兼容密钥、平台 actor、Workspace 所有者及密钥创建者均不是隐式接收者。策略变更或撤销使旧冻结授权失效。

发布保留 `owner_type='run_output' / owner_id=origin_run`，并原子设置 `manager_type/id` 及标准 `principal` 保留 pin。具名管理者随后在运行完成或重启后使用现有账号 Artifact API。重复 commit 为一次性行为，无法恢复管理者已显式释放的 pin；retain 是管理者的操作。管理者冲突拒绝整个批次。导出、读取和投递不会发布，commit 也不是默认模型工具。原始运行/会话、安装、Workspace 栅栏及冻结沙箱授权仍适用。另一运行必须接收显式输入绑定。不添加通用运行文件 HTTP 端点。

编排器的 `finally` 在完成、失败或取消时尝试有界清理，使未发布输出过期。已发布输出保留管理者选择的保留期限，包括释放宽限期。维护任务通过下文同一墓碑规则物理回收过期输出内容。Core 崩溃、清理失败或超时将以原始 24 小时过期时间为回退。保留字节不提供运行恢复能力。

较早、未发布的第 3 阶段分支使用无已证明具名管理者的私有 `run_output_commit` pin。迁移保留这些行和字节，而不暴露它们或猜测 Workspace 所有者。它们无法通过重试发布。升级此类预发布实例的运营者必须显式审计每项旧版输出，并将其映射到当前获授权的具名主体，原子建立其管理者及标准主体 pin，再移除旧 pin。全新安装永不创建这些 pin。

## 生命周期

创建产生临时资产，默认有效期为 24 小时；调用者可选择 1 秒至 7 天。Retain 创建持久的调用者所有 pin。Retain 仅变更保留期限，绝不改变授权。Release 移除调用者的 pin，并恢复 24 小时临时宽限期；重复 release 不会持续延长有效期。Delete 拒绝受到 pin 保护的资产。已过期资产无法读取或通过 retain 恢复。

业务引用与 GC 在资产上串行化：并发 retain 成功时，不得移除使用中的对象。每次下载在有界对象存储 I/O（60 秒截止时间）前提交 120 秒的 `read_lease`，然后释放它；下载期间不持有数据库事务。精确源运行与显式绑定的输入运行由现有执行/认领台账租约保护，无需另一次心跳。租约有效时，内部获授权的运行读取可以超过临时过期时间继续；账号读取仍遵守过期时间。Release 恢复 24 小时宽限期时忽略临时读取/运行引用，从而避免崩溃的使用方留下永不过期的资产。GC 在回收前修剪无效租约及引用。

Delete 提交一个拒绝后续操作的墓碑。维护任务以事务方式移除符合条件的 Artifact 行及数据库支持的字节。对于外部存储，先提交 Artifact 移除，保留 ContentObject 及其定位信息以便重试。初始清理和后续扫描均在删除外部字节之前检查同一 Workspace 中剩余 Artifact、内容别名及 Skill 版本。存储 I/O 在数据库事务外运行。删除成功后，维护任务移除仍无引用的 ContentObject。存储失败时，定位信息保持可用以供下次扫描。

创建继承 ContentStore 的上传事务行为：取消时回滚记录并安排外部清理。S3 定位信息提交前进程崩溃可能留下未跟踪上传；此阶段不增加全存储桶孤立对象扫描器。

Artifact release/delete 管理其自身存储内容，不管理独立保留的平台或监控历史。现有 `MediaReferenceText` 契约将识别到的内联图片外部化；已投递 `File.base64` 历史保留现有表示及保留期限。因此 Artifact 行/对象回收并不表示每份已投递副本均已消失。

错误：缺失、已删除及未经授权的资产 ID 返回 404，不泄露存在性；过期资产返回 `artifact_expired`（410）；删除被 pin 的资产返回 `artifact_in_use`（409）；超量读取返回 `artifact_too_large`（413）；完整性失败返回 `artifact_integrity_failed`（422）。

## 验收

Native PDF 使用 LiteLLM 能力元数据，或管理员对已由服务商确认的别名显式设置 `pdf_input` 模型能力。未知能力且没有该声明时明确失败。内容读取按每个附件对来源物化计费一次，并单独限制运行读取预算中的累计返回内容；旧版原始字节 API 继续按每次完整读取计费。

针对真实持久化执行认证后的 HTTP 与 MCP 测试：逐字节上传/下载及摘要、主体和 Workspace 隔离、有限权限、过期、retain/release/delete、畸形及过量输入、取消、GC 并发和清理失败。PostgreSQL/MinIO 验收包括受限角色 RLS，以及第二个 Core/重启后无共享缓存根目录地读取持久资产。见[跨组件测试](../CROSS_COMPONENT_TESTING.md)。成功的 base64 传输不证明模型理解了图片或 PDF。

<a id="skill-package-sources-phase-four"></a>

## Skill 包来源（第 4 阶段）

`artifact.skill_resource.create`（`POST /api/v1/artifacts/skill-resources`，MCP
`create_skill_resource_artifact`）接受 `skill_name`、显式 `revision`、`path`
及可选 `ttl_seconds`。创建要求同时具有来源查看及 Artifact 管理权限。
与其他账号 Artifact 操作类似，采用 `exposure=none`：不增加插件 Workspace 授权、
生成的 Workspace SDK 方法、默认模型管理工具或 `lbctl` 命令。

四项来源决策如下：

1. **身份。** 注册时解析名称及修订，再绑定不可变版本 UUID、包内容引用及规范文件路径。
   文件摘要、大小及 MIME 描述所选文件，而非整个归档。
   后续读取解析已存储版本身份，绝不使用 `latest` 或当前 Skill 名称。
   同一所有者/版本/路径重复注册返回相同的确定性 ID，不续期。
   已过期或已删除引用必须先被回收，才能再次注册该身份。
2. **授权。** Workspace 引用归创建它的账号或 API 密钥所有；
   知道 ID、共享 Workspace 成员资格或添加保留 pin 均不赋予授权。
   运行使用方必须使用现有已安装 ExecutionAPI 工具路径及冻结的已激活 Skill 修订，
   而非新的任意按 ID 动作。
   Workspace Skill 来源无法转换为普通运行输入来绕过来源授权。
   运行所有的来源使用现有 `call_tool` 安装授权、持久化的 `activated_skills` 修订及活动运行租约；
   每次读取重新检查绑定运行。
   不增加通用来源发布或跨运行按 ID 动作。
3. **生命周期。** 来源 Artifact 引用现有包及保留的版本。
   外键保护及普通读取租约在活动元数据或读取仍依赖包时保护该包。
   Artifact GC 仅删除来源引用元数据，绝不删除归 Skill 子系统所有的字节。
   移除当前 Skill 目录条目仍保留已保留版本。
   这不是新的包版本 GC 策略，也不承诺最后一个 Artifact 消失时删除已保留包。
   迁移 0052 在来源引用仍存在时拒绝降级，防止旧版读取器误将包字节视为所选文件。
4. **存储。** 使用数据库 Skill 仓储的权威不可变包、完整性检查及有界归档读取器。
   Artifact 来源读取共享旧资源路径的每 Core 有界 LRU 归档缓存（32 MiB，最多 256 条），
   而非独立缓存或持久副本。
   每次读取仍验证活动作用域版本/内容元数据、摘要及清单，以及来源授权；
   缓存命中不构成读取权限。
   冷启动的替换 Core 从权威存储获取包。
   不将单独文件或整个包复制进 Artifact 所有的 ContentObjects。
   清除缓存不会改变来源身份。仅文件系统的包明确失败，而不回退至可变路径或复制到第二存储。

现有 `read_skill_resource` 文本结果保持兼容。
数据库支持的运行 Skill 注册验证有界来源字节。
每次运行每个不可变 Artifact 的来源物化仅计费一次，每文件限制为 256 KiB，每运行 1 MiB。
独立的每运行 1 MiB 预算统计累计返回的 JSON UTF-8 和媒体负载字节。
每次续读重新授权来源，即使此前已为其物化计费。
旧版文本路径不变。结构化二进制结果必须经过共享 Artifact 读取器及现有模型内容适配器；
携带 base64 的普通字符串不是模型媒体输入。
Native PDF 能力检查与缺乏页面渲染的现状不变。
见[第 4 阶段验收交接](../review/artifact-phase4/README.md)获取验证边界；
只有文档描述的行为本身不是验收证据。

## 插件与知识文件使用方（第 5 阶段）

七项操作 `artifact.create`、`get`、`read`、`read_content`、`retain`、
`release` 及 `delete` 以 `exposure=all` 准入插件主体。
所有者是其可信安装 UUID，而非调用者选择的 author/name 或账号。
每次调用重新验证启用的当前安装及有效授权，包括捕获后已过时的 RequestContext。
替换安装 UUID 无法读取前驱安装的文件。
逐个声明操作 ID：`artifact.*` 也会展开到仅账号的 Skill/发布操作，因此被拒绝。
账号/Skill/运行资源不会转换为插件所有资产。

插件 JSON RPC 创建使用有界 `content_base64`；解码及插件原始读取上限为 256 KiB。
原始读取返回 `metadata` 与 `content_base64`；结构化读取使用现有共享读取器。
现有 HTTP 字节及账号上传/下载响应保持不变。
Retain 为安装私有 pin，而非授权；任何活动业务引用仍存在时拒绝删除。

`knowledge.file.store_artifact(kb_uuid, artifact_id, parser_plugin_id=None)` 是
账号/API 密钥操作及 HTTP `POST /api/v1/knowledge/bases/{kb_uuid}/files/artifact`；
MCP 暴露 `add_knowledge_file_artifact`。它保留索引任务 ID 响应，并在导入期间将知识文件持有者绑定至已授权字节。
它拒绝 Skill/运行来源，而不是削弱原有约束。
KnowledgeEngine 旧版 `get_knowledge_file_stream(storage_path)` 仅对当前已安装且分配给该知识库的引擎解析不透明 `artifact:<knowledge_file_uuid>` token，再使用通用持有者读取。
Token 不是文件系统路径或独立权限。
删除文件/知识库仅释放其持有者。
现有上传及文件 ID 保持兼容；被拒绝的 Artifact 读取不得回退至无作用域的旧版存储访问。

选择外部解析器时，如果 LangRAG Artifact 的大小至少为 512 KiB 或大小未知，Core 先领取该文件，再等待以 Workspace 和知识库为键的本地槽位。等待发生在原件读取之前、数据库事务之外。这限制了 LangRAG 串行摄取期间同时保留的大型解析输入及结果数量。在同一 Core 进程内，知识库重新加载时共享该槽位。旧版上传键、较小文件及其他引擎绕过此队列。

LangRAG 对每次新增上传检查知识库的 `retain_originals` 设置，
包括旧向量知识库、Artifact 导入及单独 ZIP 成员。
该设置默认为 false，与向量索引独立。
关闭保留时成功摄取后，Core 释放文档原始文件持有者并清除其 `artifact_id`。
其他持有者及共享内容保留不变。
临时内容遵循正常清理。Core 托管的 LangRAG 知识库单独保留解析后的 Markdown 及其图片引用。
修改设置不影响现有文件。其他引擎保留现有存储契约。

Workspace 读取者拥有
`resource.view` 时，可通过 `GET /api/v1/knowledge/bases/{kb_uuid}/files/{file_id}/original`
下载已保留的原件。Core 在请求知识库及 Workspace 中查找文件，并使用其业务持有者读取。
文件及知识库删除撤销此路径。下载保留字节、禁用缓存并使用附件 disposition。
PDF 与 Markdown 由已认证读取者渲染。

拥有 `resource.manage` 的 Workspace 成员可使用
`PATCH /api/v1/knowledge/bases/{kb_uuid}/files/{file_id}` 和 `{"file_name":"New name.md"}` 设置文档显示名称。
文件列表并排暴露可选 `display_name` 与原始 `file_name`。
读取者继续使用原有标识符获取原件及其索引。

同级 `chunks` 端点接受 `offset` 和 `limit`（1–100），
返回单独的已索引段落。历史 LangRAG 集合保留其原始后端，并按文件的引擎文档 ID 过滤。
`total: -1` 表示无法获得计数。保留的原件与已索引段落为独立资源。
这两个读取操作通过 HTTP 向账号和 API 密钥提供，不对模型工具暴露。

SDK 便捷代理 `self.plugin.artifacts` 和 `ctx.api.artifacts` 使用现有 Workspace action，
不添加新协议 action 或能力标志。
返回带类型的元数据及解码字节，同时将 Host 业务错误保留为
`ArtifactOperationError(code, details)`。运行代理必须同时通过其活动运行与冻结的 Workspace 操作边界。
在现有 Workspace 目录中发现支持情况，包括 `content_base64` 创建 schema；
不受支持或未获授权的 Host 显式失败，绝不回退至存储路径。
独立旧版 Runtime 可以转发现有 action，但经旧版跳点的取消仅为尽力而为。
协调的 Runtime 代码为 Artifact Workspace 调用转发取消；调用者取消不证明已完成的变更被回滚。
现有上传字段及运行 UUID 句柄不变。

持久旧版 `/api/v1/files/images` 和 `/api/v1/files/documents` 上传保留
`file_key`/`file_id`，另返回 `artifact_id`。
ContentAlias 和 Artifact 共享一个 ContentObject。别名具有独立持久持有者；
删除它仅释放该持有者。非持久旧版上传仅保留旧响应字段，既有不透明键不会自动迁移。
知识文件绑定只接受账号/API 密钥所有的普通上传；
即使已发布运行输出，仍与 Skill 包来源一起被排除。
持久知识库删除栅栏阻止新准入。失败或不确定的删除保留持有者及可重试栅栏，
而非删除可能仍活动的字节。

便捷辅助函数接受 Python bytes 并返回 Pydantic 元数据/数据（或结构化元素），
业务失败时抛出 `ArtifactOperationError`。生成的 `workspace.artifact` 方法则保留标准
`ok/result/error` envelope 和 JSON `content_base64` 字段。
共享插件辅助函数继承活动调用/运行作用域，不能在已逃逸调用结束后复用它；
这不是绕过运行授权的全局插件对象。

知识文件列表增加可为空的 `artifact_id`；摘要/大小/MIME 不作为新列表字段。
持久 `KnowledgeBase.deleting` 栅栏在 Core 重启后仍有效。
上游删除失败、取消或结果未知时保留 Runtime、文件及持有者；显式删除重试恢复清理。
删除完成前不准入新的摄取。活动或中断的摄取在设置栅栏前阻止删除，
而不是释放仍需要的来源。
