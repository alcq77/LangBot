# 4.11 官方 Runner、KnowledgeEngine 及 misc 源码台账

集成基线：`origin/main` 的 `9be9e9291ebc848c6fdd8006c50e6226bd822649`（集成前获取）。除非行中另有说明，每个 `source tree` 是提交 `bb34232fd`（共享部署位置提交）中指定插件目录的 Git tree 对象；审查时解析它，它标识已提交的源码，而非构建 ZIP、规范化制品摘要、签名或公开市场版本。下列版本为集成清单版本，**不是已验证的在线版本**。作者命名空间为 `langbot-team`；表格覆盖全部 40 个已发布 ID（13 个 Runner、5 个 KnowledgeEngine、22 个 misc）。

| 官方 ID | 清单版本 | 源码树 | 部署位置声明 | 源码路径 |
| --- | --- | --- | --- | --- |
| LocalAgent | 0.2.1 | `3c30db89ad68360b1e21f47f4ceee672fe6836be` | 共享候选 | 四个 Runner `8bb55ec` |
| RunnerDemo | 0.2.1 | `03bbc3189f7b482bd1284452ea09983a8cacb3bb` | 共享候选 | 四个 Runner `8bb55ec` |
| ACPAgentRunner | 0.1.16 | `a5fcac59610a67957cc7c2b136eb55bb3dfb6d43` | 仅专用 | 九个 Runner `ede6756` |
| ClaudeCodeAgent | 0.1.14 | `d7e7442551d333166fc6fd6c2b863b3a1d4d89bb` | 仅专用 | 九个 Runner `ede6756` |
| CodexAgent | 0.1.20 | `897281bc02835e73b1877acfb34aed51fd561763` | 仅专用 | 九个 Runner `ede6756` |
| CozeAgent | 0.2.2 | `68a70ed4c243ac525f3112f1cd455c08abad1719` | 共享候选 | 身份修复 `88adecd` |
| DashScopeAgent | 0.2.2 | `5ffe08425aa5a797bf4997ef05f7a445391bfcbb` | 共享候选 | 第 2 轮修复 `55a5c76` |
| DeerFlowAgent | 0.2.1 | `4cfb268a2d37f42018fa18e4f47fc4e4aa2f8221` | 共享候选 | 共享适配 `98c0957` |
| DifyAgent | 0.2.2 | `086e802f1de6cbe55c930917cb30de119b35a399` | 共享候选 | 身份修复 `88adecd` |
| LangflowAgent | 0.2.2 | `9d042aa3c0790fca109f33cae6a001c5b190267f` | 共享候选 | 第 2 轮修复 `55a5c76` |
| N8nAgent | 0.2.2 | `eb6a1a3af25c88e72afb3524c99936091c061799` | 共享候选 | 身份修复 `88adecd` |
| TboxAgent | 0.2.2 | `5bc35b3af58b63610575bb6a3757e74c0fa945a4` | 共享候选 | 身份修复 `88adecd` |
| WeKnoraAgent | 0.2.3 | `96f95a55398e4bf7d518967c8635179df0280706` | 共享候选 | 身份修复 `88adecd` |
| DifyDatasetsConnector | 0.2.1 | `7f6c4dc7833407be49eb2acf9957ee734fd90f7e` | 共享候选 | 驳回修复 `e48fb85` |
| FastGPTConnector | 0.2.5 | `64bbad87f592d91c7a3b9fd4c39306762aac91ac` | 共享候选 | 禁止跨知识库接管 `504cc46` |
| LangRAG | 0.2.2 | `df66cee971f7a6efdfe99700f8848358b1626e06` | 共享候选 | 驳回修复 `e48fb85` |
| LongTermMemory | 0.2.1 | `27ae4cc73c7da423c0eb86bf14b768ba16349e61` | 共享候选 | longterm-memory 0.2.1 `00b5869` |
| RAGFlowConnector | 0.2.4 | `ea170965afb27777d8449a92d45554c9210c5630` | 共享候选 | 禁止跨知识库接管 `504cc46` |
| AgenticRAG | 0.1.6 | `133c5f6e1b46945e89c478061bcea7f5606e43d5` | 共享候选 | misc 适配 `98c0957` |
| AIImagePlugin | 0.1.6 | `c64cab897d550741bb90b00d523d9727c3128a30` | 共享候选 | misc 适配 `98c0957` |
| AutoTranslate | 0.1.5 | `4c5feb7c5b83ed23613f71950148df69af9c3295` | 共享候选 | misc 适配 `98c0957` |
| DailyLimitPlugin | 0.3.3 | `26d3dc3c7c2b1e4e9cd70815cfafa256c83b3fca` | 共享候选 | 第 2 轮修复 `55a5c76` |
| EssentialCommands | 0.1.10 | `ca30d9a12e6f7712337efae01a4db7ebe6a38082` | 共享候选 | misc 适配 `98c0957` |
| FAQManager | 0.1.3 | `99a4f66cfc9964626120e257b9b17ff91f712590` | 共享候选 | 第 2 轮修复 `55a5c76` |
| GeneralParsers | 0.1.11 | `65dc1b42004b965a7997f97466860238f51fea28` | 共享候选 | 第 2 轮修复 `55a5c76` |
| GitHubKit | 0.2.2 | `cdda2dbe6a90943955e8facef598ab4baa4365c2` | 共享候选 | misc 适配 `98c0957` |
| GoogleSearch | 0.1.7 | `28bc6e579f3a60f421efcce6f147d1bca24b9f36` | 共享候选 | misc 适配 `98c0957` |
| GroupChatSummary | 0.1.4 | `5055015e9afb2105a25a4052260d5a1e078f3900` | 共享候选 | misc 适配 `98c0957` |
| HelloPlugin | 0.1.4 | `15436f403fcba42f4a1c0b6d8d2fcc2f0c18c3dc` | 共享候选 | misc 适配 `98c0957` |
| HumanTakeover | 0.1.6 | `647be5ffec836431c0803eff2d9cffb8a89f16a3` | 共享候选 | 第 4 轮修复 `447f267` |
| KeywordAlert | 0.1.3 | `64d94859264916fee18328b8bc9a1500da68a775` | 共享候选 | misc 适配 `98c0957` |
| MCBotPlugin | 0.1.2 | `b3e59e3836c2a2661e4a334951a4a8e7fb7085ff` | 共享候选 | misc 适配 `98c0957` |
| PowerContext | 0.1.2 | `b288e471720bfabc50901578e509a3263c4bd65a` | 共享候选 | 第 2 轮修复 `55a5c76` |
| QWeather | 0.1.6 | `27586a59a7d0ac8ef9960e14d655cf566a1403ba` | 共享候选 | 第 2 轮修复 `55a5c76` |
| ScheNotify | 0.2.6 | `1178657c2e031a9a3fa4251c2cedbfb2f5daf6f2` | 共享候选 | 第 2 轮修复 `55a5c76` |
| SysStatPlugin | 0.2.5 | `717e9a078a8bab7880496d022bce5acde886c582` | 共享候选 | misc 适配 `98c0957` |
| TavilySearch | 0.1.5 | `e6ba92c17d8af6addbf5164f9a792e99259e9e9a` | 共享候选 | misc 适配 `98c0957` |
| URLSummary | 0.1.9 | `488921b8e8def507e5a6c84e69f7b22843bffa88` | 共享候选 | 第 4 轮修复 `447f267` |
| WebSearch | 0.1.10 | `a5bf9fc52b3d5ac8d7ba90c311ac96c0fa1189ca` | 共享候选 | 第 5 轮修复 `649170e` |
| WordFSRS | 0.2.3 | `36b6d81abce98dcd315f134b8374a10682b6fb1a` | 共享候选 | misc 适配 `98c0957` |

在 `bb34232fd` 后重新集成的行：**LangRAG** 和 **LocalAgent** 在 `9c68078`，**RunnerDemo** 在 `31c3119`（其证据测试及组件顺序修复），**WeKnoraAgent** 在 `b085fdf`，均为 0.2.1。LangRAG 重新对已派发但调用者取消的向量变更以及计数不是非负整数的回复设置栅栏；遥测失败不再使其描述的操作失败。LocalAgent 的树仅在移除的测试和锁文件版本上不同。RunnerDemo 的树增加仓库内双绑定测试及 README 说明；WeKnoraAgent 缩小 `SHARED_RUNTIME.md` 身份段落的范围，使之符合客户端实际发送的内容。`misc/GeneralParsers` 不属于此台账：其裁剪后的测试树使版本变为 0.1.9。

**认证被驳回后在 `e48fb85` 重新集成：** **DifyDatasetsConnector**、**FastGPTConnector** 和 **RAGFlowConnector** 0.2.1 以及 **LangRAG** 0.2.2 拒绝无法读取持久栅栏存储的变更（读取失败不缓存），共享一个字节完全相同的 `dispatched()` 辅助函数，在派发前设置栅栏并在确定性回答时清除栅栏，将每条记录的文档映射绑定至连接器的规范化上游目标，使删除操作在任何远程调用之前拒绝其他上游的映射。**CozeAgent**、**DifyAgent**、**N8nAgent** 和 **TboxAgent** 0.2.1 以及 **WeKnoraAgent** 0.2.2 从当前调用的安装绑定解析上游身份，并在缺失绑定的共享 worker 中拒绝（五个字节完全相同的 `scoped_identity.py` 文件）；Dify 另外接受一次旧所有者的人类输入续接，并重写为当前所有者。证据：认证套件 `146 passed`；LangRAG 通过 pytest 与 CI unittest runner 均为 `19`；共享 Agent 身份套件在 CI 中由隔离解释器工具执行；五个 KnowledgeEngine 归档均在本地构建（`DifyDatasetsConnector-0.2.1.lbpkg`）。Windows 审查主机无法完成 SDK 仅 POSIX 的 RPC/文件传输阶段，因此该阶段仍仅在 CI 进行。

**`88adecd` 后续修复：** 五个共享 Agent（Coze/Dify/N8n/Tbox 0.2.2，WeKnora 0.2.3）不再回退至每运行厂商身份——没有可信 Host actor 的 `sender` 模式运行在构建任何上游客户端前以插件自己的 `<plugin>.identity_unavailable` 代码拒绝，且计算出的身份不包含运行 ID 或 worker 修订（WeKnora 以前在构建客户端后解析身份，现在和另外四个一样先验证）。`http-certification-tests/test_isolation.py` 证明拒绝类别及代码、`run()` 报告携带该代码的单个 `run.failed`，且从不构建厂商客户端类；四个 `user-id-source` 插件的 36 个 README 及五个 `SHARED_RUNTIME.md` 文件记录该规则。本地证据：7/7 独立插件套件、21/21 隔离认证用例、570 通过，只有 6 个已知的仅 Windows 厂商 worker 失败，ruff 无问题。`deerflow-agent` 和 `langflow-agent` 仍含未调用的 `_get_user_tag`，带旧每运行回退；它绝不到达厂商，故未修改。

**`057ace8` 后续修复（FastGPTConnector 和 RAGFlowConnector 第二次被驳回）：** 两者 0.2.2 现将派发前栅栏作为前置条件，并仅在结果记录后释放。Host 写入栅栏失败抛出 `FencePersistError`，在任何远程调用前终止（之前仅记录日志并仍发送请求，导致 worker 在内存中隔离知识库，却没有持久记录）。`dispatched()` 拒绝已设栅栏的知识库（`FencedKnowledgeBaseError`），包装后的操作涵盖服务商请求、响应验证及持久映射/墓碑写入，因此无法解码的响应体或确认之后发生的取消会让知识库保持栅栏。移除 RAGFlow 的 GraphRAG/RAPTOR `except Exception` 吞异常逻辑：服务商回答的非零代码为已解决答案，而未解决结果传播并停止链条，因此 RAPTOR 成功不能再清除 GraphRAG 栅栏。认证为 `156 passed`，10 个新用例均证明在变更前代码失败。`DifyDatasetsConnector` 保留此前尽力持久化及返回时释放的行为：其 0.2.1 已通过审查且制品有意保持不变，因此共享 fixture 不对其断言更严格的生命周期。

**`23e0717` 后续修复（同两连接器第三次被驳回）：** FastGPTConnector 和 RAGFlowConnector 0.2.3 关闭另外三个发现。 (1) `is_ambiguous_http_failure` 原先对每个 HTTP 状态释放保护；现在仅对协议确认的拒绝（4xx 响应，或从未建立的连接）释放，对 5xx/网关答案保留栅栏，因此可能提交后到达的 500 不再允许后续变更覆盖未知远程状态（FastGPT 上传及删除处理器针对这些结果抛出 `AmbiguousMutationError`，仅对 4xx 报告已解决拒绝）。(2) 首次栅栏加载原先按安装无锁缓存，而操作按知识库加锁，因此在同级清除前开始读取的快照可在清除后装入，且绑定随后标为已加载，导致已解决知识库被无限阻塞。读取现在通过每绑定锁实现 single-flight，若其下方栅栏代次变化则丢弃并重新读取（有界）。(3) RAGFlow 混淆知识库身份与集合身份：摄取以 `context.get_collection_id()` 作为配置、映射、锁和栅栏的键，而创建与删除使用 `knowledge_base_id`，导致同一知识库可能有两个身份、丧失互斥，且删除无法找到上传记录；现在全部以 `context.knowledge_base_id` 为键，`_kb_identity` 优先使用该属性而非集合 getter，已写入集合键的记录在唯一旧版匹配后迁移（不明确的匹配则拒绝并要求协调）。认证为 `177 passed`（21 个新用例），均证明在变更前代码失败。`DifyDatasetsConnector` 和 `LangRAG` 保持未修改：共享分类器的 5xx 规则因此未应用于已通过自身审查的 DifyDatasets。

**`52465b4` 后续修复（FastGPTConnector 0.2.4）：** 第三次驳回仅指出 RAGFlow 的知识库/集合混合身份，但 Host 契约表明两连接器均存在问题。`LangBot/src/langbot/pkg/rag/knowledge/kbmgr.py` 将 `'knowledge_base_id': kb.uuid` 和 `'collection_id': kb.collection_id or kb.uuid` 放入摄取及检索上下文，而 `on_knowledge_base_create` 及 `call_rag_delete_document` 始终传入 `kb.uuid`；SDK 的 `get_collection_id()` 返回 `collection_id or knowledge_base_id`，所以绑定到现有向量集合的知识库使摄取获得不同于创建及删除的键——两把锁、两个栅栏，并产生删除无法找到的文档映射。FastGPT 现在将已存储配置、上传意图检查、待处理意图、创建映射、删除墓碑及派发身份以 `context.knowledge_base_id` 为键，且 `_kb_identity` 优先使用参数的 `knowledge_base_id` 而非集合 getter；较早修订写到集合键下的记录在唯一旧版匹配后迁移（不明确匹配拒绝）。检索路径无需改变：不串行化，只读取上下文创建设置。认证为 `180 passed`（三个新用例，各自在变更前失败），两软件包共享函数现在除 docstring 外完全相同——`is_ambiguous_http_failure`、`_load_fences`、`_read_fences`、`_bump_fence_generation`、`dispatched`、`fence`、`clear_fence`、`_kb_identity`、`_legacy_document`、`_migrate_legacy`、`_load_document`、`_save_document`。

**`504cc46` 后续修复（同两连接器第四次被驳回）：** 前两轮新增的基于扫描的旧版迁移本身不安全，现已从两包移除（FastGPTConnector 0.2.5、RAGFlowConnector 0.2.4）。知识库 A 有记录映射而 B 没有时，B 下的删除接管 A 的当前记录，将 A 的配置复制到 B 的键下，并在上游目标与数据集匹配时删除 A 的上游文档。删除 `ConfigStore._legacy_document`、`ConfigStore._migrate_legacy` 及调用它们的 `_load_document` 分支；`_load_document` 只解析请求知识库的精确映射（规范记录，或同一知识库自身写入且携带旧 Host 修订的文件 UUID 的记录，仍拒绝歧义匹配），没有匹配时拒绝，不发服务商请求且不写存储。因此摄取不再误将其他知识库的待处理记录视为自身意图。历史集合键数据现在仅通过显式协调迁移至规范键。认证将每插件两个迁移用例替换为跨知识库删除用例（变更前代码失败：`delete_document('B', 'shared-doc')` 返回 True 并派发 A 的删除）以及无错误意图用例；套件保持 180 passed。上方两条说明描述此提交撤回的迁移——记录的是历史，而非当前行为。

37 个源码候选声明 `shared-runtime-v1` 及 `stateless-v1`（22 个 misc 插件在 `98c0957` 加入）；三个保持专用（三个原生编码 Runner，其进程本地 daemon hub、共享工作区根目录及 worker-HOME 凭据无法由一个进程服务两个安装）。四个 KnowledgeEngine 插件从专用转为共享候选：其锁及栅栏以（安装绑定、知识库身份）为键，持久化至安装绑定的 Host 存储，在安装撤销时释放，且仅派发后结果未知的变更设置栅栏。不明确上游变更仍需要人工协调，但该要求在专用及共享部署下相同，不是部署阻塞项。没有一个被声称已认证或在生产共享。源码树身份包含仅集成的 SDK 要求修正：来自 `8bb55ec` 的四个 Runner 候选现要求 `langbot-plugin>=0.7.4,<0.8`，LangRAG 也要求相同版本而非 `==0.6.1`；所以其源码树刻意不同于路径末端。CI 和契约修正随后改变部分源码树；逐插件 tree 列标识当前 PR head，而非此前路径末端。

**`98c0957` 的 misc 适配：** 所有 22 个 `misc/*` 插件及三个未经认证的 Runner Agent 现均声明 `shared-runtime-v1` + `stateless-v1`。各自在每调用中解析租户配置及凭据，按完整安装绑定（`instance_uuid:workspace_uuid:installation_uuid`，排除 Runtime 修订使升级不产生孤立记录）为进程缓存的租户状态设键并在 `on_installation_revoked()` 中释放；将相同作用域 token 携带在持久行键中（Host 行键为 `[instance_uuid, workspace_uuid, owner_type, owner, key]`，没有安装维度）；为分离租户工作重新进入 `bind_invocation(handler, config=…, binding=…)`，并按绑定注册；将阻塞 IO 移出共享事件循环（`async` 客户端或 `to_thread`）；修复一个共享可变默认参数。证据：每插件一个套件且均通过，每个修复记录在变更前源码上失败的断言（其中多个在 HEAD 副本上复现，例如 PowerContext 的安装 B 发送安装 A 的 token、DailyLimit 两个安装写同一行、WordFSRS 两安装共享同一牌组行、WebSearch 默认列表泄漏），以及 `.github/workflows/misc-tests.yml` 在各自 venv 和解释器中运行每个 misc 套件。`Runner/{dashscope,deerflow,langflow}-agent` 增加逐插件套件并移除一个未调用的每运行身份辅助函数；`Runner/acp-agent-runner`、`claude-code-agent` 和 `codex-agent` 按设计保持专用。逐插件说明已知限制（例如 WordFSRS 不迁移已有旧牌组行，因此部署位置切换后从空状态开始；WebSearch 的站点适配器仍同步，但在线程 worker 中运行）。声明标记不构成认证，未从此 head 构建归档。

**`55a5c76` 的第 2 轮修复（已部署批次中重新提交的 13 个插件有 11 个被驳回）：** DashScopeAgent 和 LangflowAgent 0.2.2 在显式空 Context 中构建可选资产网关的共享监听器并调度其连接任务（`create_task(..., context=contextvars.Context())`），因此 accept 句柄不再保留首次调用的配置和已撤销授权，仅已验证运行 token 进入注册自身上下文；coze/dify/n8n 交付相同的、字节完全一致的 `pkg/asset_gateway.py` 且已认证，因此有意保持不变。WebSearch 和 URLSummary 0.1.6 获得各自的 `safe_fetch` 模块：scheme/host/port 验证、拒绝非公开地址、每次重定向重新验证、连接到已验证 IP 字面量、恢复 TLS 验证（移除 `ssl=False`）、原始及解压后字节上限、限制解析输入、超时、协作中止，以及 WebSearch 的有界并发。DailyLimitPlugin 0.3.3 和 FAQManager 0.1.3 使用 DOM API 重建管理页面（无租户值进入属性或 `innerHTML` sink），DailyLimitPlugin 在一次安装级事务内读取/修改/序列化/等待持久化，并显式回滚。HumanTakeover 0.1.4 获取锁后重新验证存储失败屏障（仅显式协调可清除它），以可信机器人身份为会话键，并冻结无身份旧行；ScheNotify 0.2.6 为分离发送重新进入 `bind_invocation(handler, config=…, binding=…)`（GitHubKit 和 GroupChatSummary 已通过的模式），worker 升级时重启其循环，以 `(bot_uuid, target_type, target_id)` 为提醒键，删除时检查所有权，失败发送保留在队列中。PowerContext 0.1.2 移除进程环境 token 回退；QWeather 0.1.6 在传播之前取消并等待所有 fan-out 任务；GeneralParsers 0.1.11 在专用短生命周期解释器进程中运行每次 PDF 解析（打开 → 表格检测 → 提取 → 关闭），在取消传播前清理它，限制依赖崩溃的影响，并锁定 `PyMuPDF>=1.24.0,<2.0.0`。每项发现交付一项测试，其断言记录为在变更前源码上失败；22 个 misc 套件本地通过，Runner 隔离工具运行 10 个套件。

**`173d589` 的第 3 轮修复（第 2 轮 11 个重新提交项中有 3 个再次被驳回）：** HumanTakeover 0.1.5 将每个控制台响应归属请求它的会话（单调加载序号加显示数据所属键，切换时使进行中响应失效并锁定发送，不可变的已捕获回复目标，对接管响应和轮询回写实施相同检查）；URLSummary 0.1.7 和 WebSearch 0.1.7 使 fetch 槽具有单一所有者及幂等租约（调用者释放提交失败的槽，worker 在自身 `finally` 中释放，await 受到 shield 保护避免等待取消导致队列 future 取消，运行中 worker 永不提前释放），对每条错误消息、异常文本及链式 traceback 中的 userinfo/query/fragment 脱敏，并在 WebSearch 整个同步生命周期强制实施绝对截止时间与取消（DNS 在轮询辅助线程执行，有界截止时间的 connect，watch 线程关闭 socket，使延迟 TLS 握手、状态/请求头解析及正文读取均结束）。本轮后认证状态：最近两轮重新提交的 25 个插件中有 22 个以当前版本获批准（第一批 14 个——DeerFlowAgent、AIImagePlugin、AgenticRAG、AutoTranslate、EssentialCommands、GitHubKit、GoogleSearch、GroupChatSummary、HelloPlugin、KeywordAlert、MCBotPlugin、SysStatPlugin、TavilySearch、WordFSRS——及第二批 8 个——DashScopeAgent、LangflowAgent、DailyLimitPlugin、FAQManager、GeneralParsers、PowerContext、QWeather、ScheNotify），此次修复的三个等待重新提交，HumanTakeover 为 0.1.5，URLSummary 和 WebSearch 为 0.1.8（第 3 轮修复之后，CI 暴露 Linux 上 abort watch 关闭的 socket 会读取为干净 EOF，导致中止 fetch 返回正常截断文档；EOF 路径现在重新检查停止标志及截止时间，读取后路径抛出 `FetchAbortedError`，正文短于声明的 `Content-Length` 时抛出 `TruncatedResponseError`，每条退出路径重新检查中止状态，测试通过脚本化 socketpair 对端实现跨平台独立性。

**`447f267` 的第 4 轮修复：** 上述三个再度被驳回，现为 HumanTakeover 0.1.6、URLSummary 0.1.9 和 WebSearch 0.1.9。HumanTakeover 按会话保留草稿（`openSession` 保存离开会话的文本及暂存附件、递增草稿代次并恢复目标会话的草稿），而非仅清空待处理值；附件读取在选择时捕获会话键及代次，除非两者仍匹配，否则丢弃；附件携带所有者，仅发送目标所有的附件；回复结果、草稿清理及接管回写绑定至发送会话及代次——关闭审查者的探测：延迟读取将一个会话文件暂存到另一会话编辑器，某对话的回复重绘了另一对话。URLSummary 和 WebSearch 用固定、具有背压的解析器线程池替换分离 DNS 辅助线程（四个 worker，对八个未完成查询的有界信号量在提交时非阻塞获取，耗尽则抛出 `ResolverBusyError`），worker 只有在 `getaddrinfo` 真正返回后释放槽，因此超时或取消的等待者永不释放仍在运行的解析预算；审查者测量（12 次超时 fetch 留下 12 个活动解析线程）现在稳定为四个 worker、八个进行中查询及受控拒绝。两个 fetch 模块除 docstring 外仍字节相同。本批其他 22 个插件以当前版本保持批准。

**`649170e` 的第 5 轮修复（WebSearch 0.1.10）：** HumanTakeover 0.1.6 和 URLSummary 0.1.9 本轮通过；WebSearch 因一个剩余漏洞被拒绝——编码正文原先无上限，解码器复用一个 zlib 对象且仅检查 `unconsumed_tail`，因此第一个压缩流结束后到达的数据停留在解码大小上限之外的 `unused_data`（审查者探测返回正文 `OK`，保留 8388608 尾随字节且无大小错误）。现累计限制读取的编码字节（解码上限加一个 64 KiB 块的余量），仅支持恰好一个压缩成员，并由解码器记录解压 EOF：拒绝向流已结束的解压器提供数据，拒绝在块中结束的尾随字节，并拒绝流结束前耗尽的来源——这正是验证 gzip CRC 或 zlib 校验和的条件。`misc/URLSummary` 有意未修改：其已认证 0.1.9 的 `safe_fetch.py` 副本具有相同潜在漏洞，因此两模块现在依据决策不同，记录在 WebSearch 模块 docstring 和 `SHARED_RUNTIME.md`；修复 URLSummary 将需要独立审查轮次和新版本。

**证据类别：** 共享 Runner 的 `probe_two_bindings.py` 使用真实 SDK Worker 及合成 Host/厂商 fixture，覆盖全部八个共享 Runner Agent（coze、dashscope、deerflow、dify、langflow、n8n、tbox、weknora），断言一个对象图、每绑定凭据及每绑定厂商调用；其合成制品摘要不是已构建归档哈希。KE 的 `shared_subprocess_probe.py` 以及纳入版本控制的 JSON 证据使用真实 SDK 子进程及本地 Host 向量/存储/embedding fixture；探测现在也接受连接器目录，因此五个 KnowledgeEngine 候选均有真实子进程双绑定证据，`verify_candidates.py` 构建并执行全部五个归档，包括 LongTermMemory。LongTermMemory 原先探测中的清单覆盖不再是部署位置差异。它们仅证明实际调用的操作，不证明真实厂商/服务商执行。RunnerDemo 双绑定证明现已在仓库内且可复现（`RunnerDemo/tests/test_shared_runtime.py`：一个真实 SDK worker、两个 `InstallationBinding`，均解析为同一个 `PluginContainer`，包括经处理器自己的槽注册表解析；使用未提交的临时测试工具对每绑定容器变异证明身份断言失败）。早先路径归档 `f790d29d…` 不在此树中，且此处没有任何东西是集成 PR head 的归档。四 Runner 路径不提供真实服务商验收。真实服务商账号调用、已签名/下载的 ZIP 身份、独立审查、生产沙箱/网络策略，以及两个真实 Cloud Workspace 安装共享相同已认证摘要，仍未得到证明。外部 KE 连接器取消竞争及 LongTermMemory 的 Tool/Command/EventListener 写入路径仍为发布门槛；不要将成功本地 fixture 或市场徽章解释为生产证明。

未从此集成 head 构建或发布归档。任何发布前，从精确已提交源码构建每个候选，并分别记录不可变归档摘要、依赖准备、证书字段/签名、下载公开制品的回读、服务商调用及双绑定 Cloud 对象/PID/授权证据。本次集成未执行公开或生产写入。
