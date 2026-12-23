# LangRAG 知识库

验证 LangRAG 创建、文档摄取、检索及本地 Agent RAG 行为时使用本参考文档。

## 设置

1. 若 `/api/v1/knowledge/engines` 中没有 LangRAG 引擎，从 Marketplace 安装 `langbot-team/LangRAG`。
2. 确认 `LANGBOT_BACKEND_URL/api/v1/knowledge/engines` 包含插件 ID `langbot-team/LangRAG`。
3. 离线/免费测试优先使用本地 Chroma 嵌入：
   - 服务商请求器：`chroma-embedding`
   - 嵌入模型名称：`chroma-all-MiniLM-L6-v2`

重要：`embedding_models` 下必须存在 Chroma 嵌入条目。误创建为 LLM 模型的条目会出现在错误模型选择器中，且不满足 LangRAG 的嵌入模型字段要求。

## 解析器黄金用例

在当前 master 工作树上验证 LangRAG + GeneralParsers 集成时，使用 `cases/langrag-parser-golden-e2e.yaml`。

测试数据：

```text
fixtures/rag/parser-golden.html
```

黄金用例目标：

- 从 `LANGBOT_REPO` 启动 LangBot，本次运行中其应指向 master 工作树。
- 构建并安装或更新本地 `LANGBOT_RAG_PLUGIN_REPO` 与 `LANGBOT_PARSER_PLUGIN_REPO`。
- 上传 HTML 测试文件，显示解析器选择器时选择 GeneralParsers。
- 确认检索返回 `aurora-parser-rag-9137`、`GeneralParsers`、`LangRAG`，以及 Markdown 表头 `| Parser field | Golden value |`。
- 确认日志显示 LangRAG 使用外部预解析内容，而非内部兜底解析器。

本地安装注意事项：

- 如果 GeneralParsers 在安装 `PyMuPDF>=1.24.0` 时失败，阅读 `troubleshooting/plugin-dependency-install-offline.yaml`。
- 当前 LangBot master 虚拟环境可执行 `import fitz`，且 `python -m pip install --dry-run 'PyMuPDF>=1.24.0'` 报告需求已满足后，可以继续黄金用例。

## 浏览器流程

1. 打开 `LANGBOT_FRONTEND_URL`。
2. 进入 `Knowledge`。
3. 创建知识库。
4. 选择引擎 `LangRAG`。
5. 选择嵌入模型 `chroma-all-MiniLM-L6-v2` 或其他已知可用嵌入模型。
6. 冒烟/回归测试保持索引类型为 `Chunk`。
7. 上传小型哨兵文档。
8. 等待文档行状态为 `Completed`。
9. 打开 `Retrieve Test` 并查询哨兵文本。

推荐测试数据：

```text
fixtures/rag/sentinel-doc.txt
```

## 通过标准

- 新建知识库出现在侧边栏。
- 上传文档达到 `Completed`。
- 检索测试返回包含哨兵文本的上传文档。
- 浏览器控制台无意外错误。

## 文档生命周期验收

- 调用文件删除时保留上传/列表中的公开 Host 文件 UUID。Core 将引擎返回的 `document_id` 单独存储在服务端所有的 `engine_document_id` 列中并发送给引擎；不要覆盖 Host UUID 或将此映射放入创建设置。
- 删除前等待摄取任务完成。pending/processing 文件拒绝删除，避免上游文档仍在创建时丢失追踪行。
- 同时验证 Host 文件列表读回及上游不存在哨兵。Core 只有收到引擎显式 `True` 后才删除数据行；`False`、配置缺失、运行时错误及无法确认不存在均为失败，并保留数据行。连接器的 `False` 不能证明上游文档不存在。
- 已获确认的引擎 ID 在摄取失败时保留，用于清理。无映射的历史失败文件仍使用 Host UUID 兜底，须确认删除。新未确认/畸形响应为 `interrupted`，并非已确认失败。
- `interrupted` 表示 Core 无法确定远程摄取结果（取消、断连、超时、确认丢失或遗留的 pending/processing 工作）。它并非失败、成功摄取或远程静止的证明。Core 保留追踪行、任何已知引擎 ID 及源上传文件；保留清理同样保护 pending/processing/interrupted 上传。
- 运行时加载与正常文件列表操作将遗留行恢复为 `interrupted`。重新加载知识库对象必须保留真正活跃的任务。延迟旧任务不能重放已中断行，也不能将其覆盖为完成；观察到的迟到引擎 ID 仍会保留。
- 文件删除及整个知识库删除拒绝有中断工作并提供操作员指引。不得仅因任务列表为空或 Host 已重启就绕过此守卫：旧 SDK/插件操作仍可能写入。刻意不提供自动重试、强制删除或声称具备远程取消隔离。
- 恢复流程：保留 DB/存储备份；识别确切的 Workspace、知识库、Host 文件 UUID、引擎 ID（若已知）及安装；检查对应插件/上游操作；确认旧操作已停止或结束；然后由操作员协调确认的上游结果及精确映射，再清理或重新上传。绝不虚构不透明上游 ID，也不盲目设置 `failed` 解锁删除。此变更无法重建丢失的历史上传/ID。任意连接器孤立对象的自动清理不在恢复契约范围。
- SDK 摄取/删除操作签名与信封不变；旧 SDK 使用相同保守中断兜底。已有确认的异步引擎响应保留旧版 Host 完成语义（Host 摄取确认，不保证上游索引已就绪）。
- 迁移 `0025_rag_document_identity` 使历史映射保持 null：无法重建此前丢弃的 ID，亦无法恢复已删除 Host 行，需单独授权调查/恢复。降级移除映射列并丢失标识；回滚前备份。

## 本地 Agent RAG 检查

检索通过后：

1. 打开目标流水线。
2. 在 `Configuration > AI` 中将知识库添加至 `Knowledge Bases`。
3. 保存。
4. 打开 `Debug Chat`。
5. 询问哨兵内容。
6. 确认机器人回复包含确切哨兵文本。
