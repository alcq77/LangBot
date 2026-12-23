# 使用公开 BEIR SciFact 数据集的 LangBot 检索基准

本测试集通过 Core 的 Artifact API 上传已发表的科学摘要，并通过 GeneralParsers 与 LangRAG 建立索引。
测试主张通过 Core 的真实知识检索 API 和本地持久化 Chroma。
真实本地 CPU 嵌入采用 all-MiniLM-L6-v2 ONNX（384 维，输入上限 256 个 WordPiece，使用 attention mask 的均值池化及 L2 归一化）。
嵌入端点使用回环 OpenAI 兼容 HTTP。不使用外部推理或模拟嵌入向量。
本基准对生成答案、重排序或混合搜索不作结论。

## 来源及可复现输入

- [BEIR SciFact 数据集卡片](https://huggingface.co/datasets/BeIR/scifact)
  （CC BY-SA 4.0）；原始 [AI2 SciFact 项目](https://github.com/allenai/scifact)。
  下载 [BEIR 官方归档](https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip)。
  其 MD5 等于 BEIR 发布的 `5f7d1de60b170fc8027bb7898e2efca1`。
- [Sentence Transformers all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41)
  （Apache 2.0），固定至修订版 `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`。
  上游 Git LFS OID 也确认 ONNX 的 SHA-256。

<a id="setup-and-run"></a>

## 设置与运行

从一次性 Linux 检出版本的仓库根目录运行，配备匹配的插件 wheelhouse。
将下载、模型权重、收集的轨迹及计时记录保存在检出目录外。
启动器拒绝位于检出目录内的缓存及输出路径。初始化一次：

```bash
uv sync --locked --dev
uv pip install 'onnxruntime==1.23.2' 'pyarrow==19.0.1'
QA_ROOT=$(mktemp -d)
mkdir -p "$QA_ROOT/wheels"
grep -h -v '^langbot-plugin[<>=~!]' \
  plugins/Runner/LocalAgent/requirements.txt \
  plugins/KnowledgeEngine/LangRAG/requirements.txt \
  plugins/misc/GeneralParsers/requirements.txt > "$QA_ROOT/wheel-inputs.txt"
python -m pip download --only-binary=:all: \
  -r "$QA_ROOT/wheel-inputs.txt" -d "$QA_ROOT/wheels"
```

下载 wheel 时使用带 pip 的系统 Python，其平台及 Python 次版本必须与项目虚拟环境一致。
启动器记录 wheelhouse、插件归档的散列值及已安装依赖版本。重复试验使用同一 wheelhouse。
`pyarrow` 仅 WikiText RSS 测试集需要；`onnxruntime` 仅 SciFact 需要。

```bash
uv run --no-sync python -m tools.runners.vdb_benchmark_local --suite scifact \
  --profile tools/profiles/vdb-public-scifact-smoke.json \
  --plugin-wheelhouse "$QA_ROOT/wheels" --output "$QA_ROOT/scifact-smoke"
```

首次使用时启动器将固定版本的源归档、模型及分词器下载至 `~/.cache/langbot/public-rag`（可通过 `--asset-cache` 覆盖）。
后续运行仅复用已验证的缓存文件，在 wheelhouse 准备后可离线运行。
已有无效缓存文件会被拒绝而不覆盖；重新尝试前移除被拒绝文件。
数据/MiniLM 下载在临时 Core 及 Runtime 启动之前进行。那些 worker 仅使用本地资源。

基准测试前，三个资产都必须与启动器中固定的 SHA-256 散列值匹配。
输出来源清单记录这些散列值与 URL。计时期间不要在主机运行其他资源密集型作业。
每次试验更换输出目录；配置档确定性重建同一工作负载并写入增量摄取及查询回执。
中断结果会保留，但不可与完整运行比较；重跑从全新知识库开始，而非合并独立进程的数据。

## 配置档及方法

| 配置档 | 语料 | 使用的官方测试查询数 | 状态 |
|---|---:|---:|---|
| smoke | 48 | 20 | 调试集成 |
| moderate | 120 | 60 | 可重复子集基线 |
| canonical | **5,183** | **300** | 全语料/测试查询配置档 |

语料包含每个选定文档的原始标题及摘要，仅插入空白分隔符。
子集配置档通过固定种子选定测试查询，要求包含其所有相关文档，然后用带种子的随机干扰文档填充余下语料槽位。
这使语料以选定的 qrels 为条件；这些数值**不得**与已发表的全语料 BEIR 分数比较。
完整配置档因真实上传/索引/清理可能需要更大的 `--trial-timeout`（例如 3600 秒）。
如果无法确认全部计划语料摄取成功，或任一测试查询失败，则不输出检索质量。

API 每次查询最多返回 10 个文本块。
评分器将每个文本块的引擎文件 ID 映射到已确认的原始 SciFact 文档 ID，然后按排名顺序去重，不额外获取文本块。
因此宏平均文档 Recall@10 与 nDCG@10 衡量的是**实际 API 前 10 个文本块**的文档覆盖，而非后端原生搜索 10 个唯一文档。
已确认摄取清单与独立计数的已提交 Chroma 向量一并保留；记录数量不等于 HNSW 图节点数量。
预热主张只使用非测试 ID，绝不进入评分或延迟汇总。

`summary.json` 提供 HTTP p50/p95/p99/max 及测得吞吐量；包含 Core、插件运行时、Chroma 后端及本地 CPU 嵌入。
索引延迟包含观察异步任务终态的时间。显式记录测试请求样本数；短时运行的 p99 并非生产 SLO。
每文档/耗时及排序后的文档 ID 记录在 `ingest.jsonl` 与 `queries.jsonl`；配置、来源 URL、散列值、种子、选定 ID 及选定 qrels 记录于 `manifest.json`。
本测试集不捆绑语料或发布源文本。若要研究大型、具有代表性的文件的 Core RSS 大小，请使用单独的
[上传/RAG 内存测试集](vdb-benchmark-memory.md)；短 SciFact 摘要不代表大型上传能力。
