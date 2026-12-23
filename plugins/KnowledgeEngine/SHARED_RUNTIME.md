# KnowledgeEngine 共享运行时源码关卡

**六个 KnowledgeEngine 插件全部声明共享部署**（`sharedRuntime: shared-runtime-v1` +
`componentModel: stateless-v1`）：LangRAG、LongTermMemory、DifyDatasetsConnector、
FastGPTConnector、RAGFlowConnector 和 WeKnoraConnector。
部署位置和认证是独立的：本文不声称签名、市场发布、Cloud 准入、沙箱、
真实 Provider 执行或生产就绪。以下章节记录每个插件已经证明的事项及仍属于发布/认证关卡的事项；
未满足的关卡将如实列出，而不是被当作维持独占部署的理由。

## LangRAG 证据及限制

SDK 0.7.4 子进程探针 `certification-tests/shared_subprocess_probe.py` 启动独立 Python worker，
恰好创建一个 `PluginRuntimeController` / `BasePlugin` / 每种声明组件的对象，
在同一 WebSocket 传输上挂载两个不同的 `InstallationBinding` Workspace，
并断言在该子进程内对象标识相同。
两个 Workspace 使用相同 Host ID 成功摄入和检索不同标记；两者的 Page 快照均成功。
Host 的向量/存储/嵌入 API 是本地带作用域的夹具，而非生产服务。从仓库根目录复现：

```sh
PYTHONDONTWRITEBYTECODE=1 /home/rock/work/ke-shared-test-venv/bin/python KnowledgeEngine/certification-tests/shared_subprocess_probe.py KnowledgeEngine/LangRAG
```

这一单次运行无法证明撤销竞态、生产持久化、配置修订或不确定部分提交后的确定性向量修复。
之前的源码修正保留了绑定局部隔离标记、调用绑定遥测及已妥善结束的 CPU 卸载操作；
遥测仅供诊断，不是记账账本。发布/认证继续以这些独立检查为关卡。

## LongTermMemory

同一真实子进程探针临时将内存中的 Manifest 覆盖为共享模式，挂载两个 Workspace 槽位，
并用各不相同的任务局部 profile 限制调用两者 Page 的 `/summary` 端点，
证明 SDK 对象图可容纳两个槽位。
但它**未**通过 Tool、Command、KnowledgeEngine 和 EventListener 覆盖代表性写入，
也未覆盖中断的嵌套 episode 操作，因此这些仍是发布关卡。
Manifest 现已声明共享部署；探针中的覆盖仅用于保持对旧检出版本的可运行性。
使用 `KnowledgeEngine/LongTermMemory` 运行探针可复现有限证据。

## 外部连接器

Dify、FastGPT 和 RAGFlow 现对完整安装绑定内的每个知识库串行化变更，且在结果不确定的错误时设置隔离标记，
不创建携带租户信息的脱离任务；一个结果不确定的知识库绝不会阻塞同一安装中的其他知识库。
上传前先写入持久化插件存储意图；返回时，Host 文件 ID、知识库 ID、上游 ID、数据集和状态记录在安装绑定的键下。
删除仅解析所请求知识库的精确映射：规范记录，或由该知识库自身写入且携带旧版 Host 修订文件 UUID 的记录；
拒绝缺失/待处理映射及数据集不匹配的情况。没有精确映射时拒绝操作，不发 Provider 请求也不写存储；
仅在上游确认后记录删除墓碑。不会采用记录于其他知识库 ID 下的记录：
历史上按集合为键的数据仅通过显式对账迁移至规范键，而绝不通过扫描式复制。
只有已分派且结果未知的变更才设置隔离标记；确定性的调用前验证错误和普通的分派前取消不会设置。

FastGPT 和 RAGFlow 按该隔离标记安排分派和释放顺序：必须在变更分派前持久化预写保护
（先持久化后分派是前置条件，而非尽力而为；若隔离标记的 Host 写入失败，则在任何远程调用前中止变更，
抛出专用错误且不留下进程内标记）。只有确认 Provider 结果且记录 Host 结果/映射（或删除墓碑）后才释放保护，
因此分派的封装操作覆盖请求、响应验证及该持久写入。
已设置隔离标记的知识库也会拒绝分派，故后续成功操作绝不会清除较早未解决操作的标记：
操作链遇到未解决步骤时即停止（RAGFlow GraphRAG 的未知结果不再允许 RAPTOR 触发成功清除隔离标记）。
无法读取的隔离标记存储不视为「没有隔离标记」：在读取成功前，以 Host 故障拒绝变更，
且不缓存失败读取。映射还记录连接器规范化的上游目标；
对于记录了不同目标（或未记录目标）的映射，删除会在任何远程调用前拒绝。
隔离标记存放于 Host 存储内按知识库划分的键下，并有进程内缓存，
因此重启 worker 后仍拒绝该知识库，删除知识库则清除其标记。
插件也实现 `BasePlugin.on_installation_revoked`，在分派该钩子的 SDK 修订版上丢弃每绑定进程局部锁和隔离标记缓存
（langbot-plugin 0.7.4 从不调用该钩子）。已声明共享部署；集成删除仍需等待下列验证。

Host 可能已经持久化 `IngestionResult.document_id` 并在删除时传入该上游 ID，
但仅凭此源码无法证明实际部署使用哪个 Host 修订版。
此处 Provider 的 DELETE 确认尚未通过权威上游列表/读取回验验证；
远程提交后上传超时会留下持久化待处理意图，需要人工对账。
配置知识库的墓碑不得早于清理尚未解决的映射；Host 需保留文件行，直至验证上游已不存在。
对于 RAGFlow，已确认上传后解析失败时需要对账，而非盲目重新上传。
此前编写用于删除任意未记录 ID 的连接器夹具测试现按设计失败；
故意使 Host 提交脱离的取消夹具已不能代表 SDK 持有的可撤销操作。
替换夹具测试覆盖：每知识库隔离标记及同级隔离、worker 重启后的标记持久性、
删除知识库时清除标记、不确定的 Provider/传输故障、
确定性验证错误及分派前取消不设置标记、持久化标记存储无法读取时拒绝（及重试）、
拒绝删除为其他上游目标记录的映射以及撤销钩子。
对 FastGPT 和 RAGFlow，夹具测试另外覆盖隔离标记生命周期：
分派前标记不可持久化时在任何 Provider 请求前中止变更、不留下过时标记；
响应验证失败（无法解码的正文）时保持知识库隔离并拒绝下一次变更；
取消发生于 Provider 确认之后但 Host 映射/墓碑写入之前时保持标记；
未知 GraphRAG 结果在 RAPTOR 前终止 RAGFlow 操作链；
后续成功操作永远不清除更早未解决操作的标记。
真实上游 A/B 摄入、删除不存在性和取消/修订证据仍是发布关卡。

以上事项是**认证与发布关卡，而非部署位置阻塞项**：
不确定的上游结果在独占部署下也需相同的人工对账，因而不能作为维持独占部署的理由。
四个连接器均声明共享部署，尚不声称其已发布认证。

真实子进程双绑定探针 `certification-tests/shared_subprocess_probe.py` 现在也接受连接器目录：
同一个控制器/插件/组件对象图挂载两个 `InstallationBinding` Workspace
（在子进程内断言 `SAME_OBJECT_GRAPH=true`），并对本地 Host 和 Provider 夹具，
以相同 Host ID 按各绑定执行创建/摄入/检索/删除。
断言每个绑定使用自身的文档 ID 和文件字节摄入，仅检索携带自身凭据的命中项，
在相同 Host 存储键下保留自己的 `api_key`，
并仅用自己的已记录上游 ID 删除；Provider 调用日志按绑定划分。
`certification-tests/verify_candidates.py` 现构建并测试 LangRAG、LongTermMemory 和 WeKnoraConnector 归档。
这些仍为本地夹具：真实 Provider 验收仍为发布关卡。
