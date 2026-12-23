# 公开评估

通过已安装的 LangBot 插件及正常 Pipeline 调度器运行公开问题。
保留准确的模型输入、答案、用量、评判标签、配置及问题计划，
使报告的结果可复现并可检查。

首次真实 Pipeline 校准包含原始观察、源码审计及独立解析器重新摄入实验。
[校准制品](../../dev-docs/evaluation/2026-11-16-calibration/README.md)

## 评估分组

主要集成比较使用一条 Pipeline 中的 LangRAG + LongTermMemory，
以及另一条 Pipeline 中的 PowerContext EventListener。
两者均使用 LocalAgent 及同一回答模型。
增加无上下文基线和单插件消融实验，以诊断各自贡献。
显式扩展允许列表将各分组限制到预期插件。
PowerContext 是 EventListener。LocalAgent 是 Runner。

使用专用测试资源。在提问前摄入公开历史，并关闭对评估问题和答案的捕获/提取。
`pipeline.run` 为每个问题创建新会话。
LongTermMemory 导入的 `user_key` 必须匹配测试机器人标识及隔离配置。
PowerContext 作用域必须解析到匹配会话。
单独使用不同会话名称不能隔离按机器人划分作用域的存储。

## 准备公开问题计划

从[清单](datasets/locomo10.manifest.json)中的源提交下载 `data/locomo10.json`。
准备过程验证 SHA-256。
此输入配置使用纯文本对话、Source 日期和轮次 ID。
图片及数据集摘要不属于该配置。

LoCoMo 数据按 CC BY-NC 4.0 提供。
分享数据集摘录或包含这些摘录的模型输入时保留其署名及许可证。

```sh
python3 -m tools.evaluation.locomo \
  --dataset /path/locomo10.json --output /path/calibration-plan \
  --conversation-limit 1 --per-category 2 --seed 42
```

从第一个会话的每个可用类别选择两个问题。
移除两项选择参数即可使用全部 1,540 道类别 1–4 的问题。
在检查输出前完成选择。
类别 1 为多跳、2 为时间、3 为开放域、4 为单跳。

`sources.jsonl` 仅包含历史。将含 QA 标准答案的 `plan.json` 排除在摄入之外。
调优使用独立校准选择，质量报告使用预先声明的最终选择。
披露任何将已观察答案复用于调优的情况。

## 准备并冻结实验

使用 `lbctl` 或 Application Operations 处理 Provider、模型、知识库、权限及 Pipeline。
先检查已安装操作的模式。参见[操作 Skill](../../skills/skills/langbot-mcp-ops/SKILL.md)。
运行器执行已配置的 Pipeline。

复制[配置示例](profiles/pipeline.example.json)。
记录运行的 Core SHA 及本地补丁、SDK 源码/版本、插件归档哈希、模型版本、嵌入维度、
向量后端、解析器、分块、提取、检索、提示词及来源摄入策略。
各分组专属细节记录在各自分组中。
导入原始 episode 评估回忆/读取行为。
从实时对话自动提取及审查需要独立写入路径实验。

参考配置使用本地 MiniLM-L6-v2 384d，回答和评判使用 DeepSeek Flash，温度为零。
通用预算是上限。
记录各系统候选数量及实际投递输入，因为片段、已提取事实及整个会话携带的信息量各异。

集成预算测量完整 JSON `messages` 列表的 UTF-8 字节数，
采用 `ensure_ascii=False` 及紧凑分隔符序列化。
包含静态指令及事件元数据。
配置检索以适应该界限，并在模型边界验证。
运行器记录声明配置。跟踪步骤检查观测模型名称及字节数。
违反预算使协议比较失效，需要新的声明配置。

## 记录真实模型投递

将专用测试 Provider 指向 `http://127.0.0.1:8770/v1`。
通过代理进程环境提供真实上游密钥。

```sh
python3 -m tools.evaluation.recording_proxy \
  --port 8770 --upstream https://api.deepseek.com/v1 \
  --key-env DEEPSEEK_API_KEY --record /path/model-requests.jsonl

python3 -m tools.evaluation.pipeline \
  --plan /path/calibration-plan/plan.json --profile /path/profile.json \
  --output /path/run --api-key-env LANGBOT_API_KEY
```

环回代理保留真实流式处理，并记录请求、响应内容、完成状态及 Provider 用量，不进行重试。
省略认证请求头，脱敏其上游密钥。
使用公开测试数据，在发布前审查默认私有的制品。

每次 Pipeline 提交在执行前写入检查点。
超时或未知执行被保留并停止运行器。
恢复前，将查询及提交时间与监控对账。
移除过时锁前检查进程。已完成行恢复时不重复提交。
Manifest 拒绝 Pipeline/配置及问题计划变更。

```sh
python3 -m tools.evaluation.traces \
  --input /path/run/langrag_memory.json --record /path/model-requests.jsonl \
  --output /path/langrag-memory-traced.json
```

对每个分组重复。关联使用准确的当前输入和执行时间窗口，
包括 LocalAgent 的多部分事件信封。
检查预期 RAG 及记忆块是否出现在实际请求中，且不含其他问题的历史。
仅投递关联不能证明证据召回。
检索适配器必须分别保留原始候选 ID 及预算之后投递的证据。
明确统计不可用的检索跟踪。

## 评判和比较

评判器在生成后看到问题、参考及生成答案。
恢复时冻结其指令、端点、模型及解码设置。
`strict-v1` 要求所请求的事实并拒绝会改变答案的新增内容。
`topical-v1` 允许较宽泛的主题等价性。分别报告两者。

```sh
python3 -m tools.evaluation.judge \
  --input /path/langrag-memory-traced.json --output /path/langrag-memory-judged.json \
  --base-url https://api.deepseek.com/v1 --api-key-env DEEPSEEK_API_KEY

python3 -m tools.evaluation.compare \
  --left /path/langrag-memory-judged.json --right /path/powercontext-judged.json \
  --output /path/paired-report.json --seed 42 --bootstrap-samples 2000
```

比较要求完全相同的问题计划、参考、协议、模型、评判器、输入预算及执行层。
Pipeline 成功需要经验证的模型跟踪。
明确失败仍计为零分，未知执行需要对账。
报告包含成对胜负及带种子的会话聚类 Bootstrap 区间。
LoCoMo 只有十个会话，限制区间精度及泛化能力。小规模校准分数不能确定排名。

比较器根据原始请求/响应记录、问题计划内容及评判器源码哈希重新计算验证。
两个分组必须具有相同冻结评判器标识。
规范计划字段为 `id`、`sample_id`、`question`、`category`、`category_name`、
`reference_answer` 和 `gold_evidence`。
数据集适配器在计算哈希前填充这些字段。
单会话运行报告置信区间不可用。

对抽样分歧及评判器决策进行盲法人工审查。
同时报告准确率、延迟、错误及投递字节数。
分别核算摄入、提取、改写、重排序、回答、评判及失败尝试。
缺失用量保持未知。
每项结果随经审查的原始输出、配置、来源 Manifest 及代码标识一同发布。

## 评分器 v2 及旧版结果

```sh
python3 -m tools.evaluation.public_memory_metrics \
  --input /path/adapter-results.json --output /path/metrics.json \
  --k 1 3 5 10 20 --granularity session
```

行包含稳定 `id`、`sample_id`、`reference_answer`、`answer`、`judge`、
`gold_evidence_ids` 及有序 `retrieved_hits`。
每个命中项提供 `source_id` 或 `source_ids`。
多来源命中仍占一个排名。
截断之前保留重复及未映射条目。
LoCoMo 复合标注及 `D:11:26` 拼写错误规范化。
缺失标准证据和无法解析的独立 `D` 均计入明确的不可评分证据数量。
所有含参考的问题均保留在答案指标分母中。

v2 修复多重集 Token F1、缺失答案处理及来源排名截断。
保留 v1 汇总，并从原始排名行重新生成 v2。
此前去重的导出无法重建原始排名。
旧版独立系统结果仍具有诊断价值。
因缺少共享 Manifest 及模型投递跟踪，集成可比性仍未验证。

## 扩展覆盖及改进实现

对于文档 RAG，增加固定的 HotpotQA 或 MuSiQue 选择，声明语料库范围并使用相同结果契约。
运行检索上下文和提供标准证据的对照实验，以区分检索与读取器失败。
LoCoMo 开放域问题需要显式的仅来源或通用知识回答策略。

对于 Parser 比较，固定原始文件及公开结构/OCR 标准真值，例如声明的 OmniDocBench 划分。
保留页面/块 ID、阅读顺序、表格、OCR 和解析器成本。
将每种解析器输出输入同一 LangRAG 检索及下游 QA。
分别报告官方解析器指标与下游 QA。
PDF/OCR 质量需要原始文档及其标注。

利用失败每次选择一项实现变更。
比较 LangRAG 分块、混合检索、父子扩展及重排序。
检查记忆提取完整性、日期、冲突、更新和隔离。
保留引用，使记忆可追溯至原始事实。

供应商公布的准确率属于其记录的模型、评判器及回答策略。
复现供应商分数需要确切的运行配置及制品。
PowerContext 在其 LoCoMo Plus 章节声明 `qwen3.7-text-embedding`。
其单独的 90.78% LoCoMo 声称所用嵌入仍未验证。

## Linux 检查

```sh
python3 -m unittest discover -s tools/tests -p 'test_public*.py' -v
```
