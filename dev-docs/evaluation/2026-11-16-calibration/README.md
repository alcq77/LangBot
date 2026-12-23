# 2026-11-16 真实 Pipeline 校准

此次运行在 Linux101 上通过已安装的 LangBot 插件、LocalAgent 和正常 Pipeline 调度器覆盖公开 LoCoMo 问题。
八个问题来自同一会话。运行证明可复现执行，并识别实现及测量缺陷。
系统排名需要下文所述的更广泛评估。

## 来源及配置

来源为 Snap Research 的 LoCoMo，修订版本为
`3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376`。数据集 SHA-256 为
`79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`。
问题计划使用种子 42 从 conv-26 的每个类别选择两个问题。
其问题集哈希为
`4c40d67265a0144fe3545cc7bca976ded8c1d7c3eb269aa67609d3a9f5fc35ba`。
嵌入的数据集摘录保留来源的 CC BY-NC 4.0 许可证。
问题、参考答案及对话摘录用于研究评估而复制。
执行跟踪及评判标注是生成的评估制品。
[LoCoMo 来源和许可证](https://github.com/snap-research/locomo/tree/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376)

`profile.json` 记录共享协议及来源标识。
`pipelines.json` 记录四种 Pipeline 配置。
全部分组使用本地 all-MiniLM-L6-v2 384d 嵌入、DeepSeek Flash、温度零、
256 token 答案上限、仅来源指令及 12,000 字节输入预算。
字节预算包括完整的紧凑序列化 UTF-8 模型 `messages` 列表。
禁用工具、MCP、Skill、Box 及测试问题捕获。

Core 更新至 `b05872e8e1a248b9773503ad56daef27ee5550a3`，并覆盖 `476b78a23` 的记忆集成修复。
记录的本地补丁哈希标识正在运行的源码覆盖层。Core 使用源码树内 SDK 0.7.25。
已安装插件归档版本及 SHA-256 值保留在配置中。
原始 LangRAG 分组使用已安装的 0.2.2。
当前源码树包含后续插件变更，因此重新构建会产生独立候选。

四个分组为基线、LangRAG、LangRAG + LongTermMemory 及 PowerContext。
主要比较为组合分组与 PowerContext。
基线及 LangRAG 提供消融对照。每个问题使用全新 Pipeline 会话。

LangRAG 摄入 19 个带时间戳会话文件，分块大小 512、重叠 50、top-k 10。
LongTermMemory 导入 419 个原始轮次，回忆 top-k 3。
PowerContext 将相同 19 个会话作为独立 Source 摄入，使用会话提取配置，并在每个会话后刷新。
它产生 173 条活跃记忆，使用搜索限制 30 及 9,000 字节的插件上下文上限。
两个仅来源摄入审计均与原始对话完全匹配。

LongTermMemory 的原始 episode 导入覆盖其回忆/读取行为。
自动提取、候选审查及更新仍为独立写入路径实验。
来源表示方法及摄入成本是记录的产品策略。
完整端到端记忆比较也需要该写入路径。

## 观测到的校准结果

全部 32 次 Pipeline 调用成功完成。
32 个答案均有准确的真实 Provider 请求及响应跟踪。
每条跟踪都符合共享模型、生成设置及输入预算。
记忆上下文及文档 RAG 上下文均到达组合分组的实际模型输入。

| 分组 | 严格评判正确 | 最大输入字节数 | Core LLM 输入 token | Core LLM 输出 token | 评判器输入 token | 评判器输出 token |
| --- | --- | --- | --- | --- | --- | --- |
| 基线 | 0/8 | 1,880 | 4,117 | 11 | 989 | 248 |
| LangRAG | 4/8 | 6,780 | 14,274 | 231 | 1,210 | 283 |
| LangRAG + LongTermMemory | 4/8 | 8,654 | 18,346 | 249 | 1,228 | 294 |
| PowerContext | 5/8 | 6,654 | 13,604 | 176 | 1,154 | 263 |

Core 用量汇总消息的 Core 侧 LLM 调用。此配置中每个问题进行一次回答调用。
启用改写、重排序或额外 Agent 调用时，这些也计入 Core 总量。
评判器用量来自独立评判响应。
PowerContext 摄入另使用 19 次生成调用，输入 154,864 token、输出 134,157 token。
顺序刷新耗时共 697.45 秒。本地嵌入用量核算不完整。
此前诊断调用及失败设置尝试不在此校准成本表内。
这些数据描述实测阶段及其覆盖范围。

组合分组/PowerContext 的配对含三道双方均正确、一道仅组合正确、两道仅 PowerContext 正确、
两道双方均错误。仅一个会话时，无法获得会话聚类置信区间。
`paired-report.json` 保留原始评判器标签。

此次运行没有有序检索候选跟踪。制品明确记录其缺失。
模型投递跟踪证明实际输入投递。
证据 Hit@k、Recall@k 和 MRR 需要原始排名检索 ID 及预算后的证据映射。

## q6 暴露的测量缺陷

`conv-26/q6` 询问 Melanie 何时参加慈善赛跑。
标准答案为 "The sunday before 25 May 2023"（2023 年 5 月 25 日前的星期日）。
来源轮次 D2:1 日期为 5 月 25 日，内容为 "last Saturday"（上周六）。
日历日期为 2023 年 5 月 20 日，星期六。

LangRAG 及组合分组回答 5 月 20 日并明确提及星期六。
评判器因不赞同星期日而将两者均标为错误。
PowerContext 回答 "20 May 2023." 并获 true 标签，理由却错误地称该日为星期日。
原始标签及全部答案仍保留在制品中。
`review-findings.json` 记录来源/标准答案冲突及评判器不一致。
解释此校准的分数差异之前，需要盲法人工裁决及第二种评判策略。

## 已验证实现变更

- Core 现通过 GET_PROMPT 将 PromptPreProcessing 插件添加的临时系统消息投递至 LocalAgent。
  在添加逐轮内容之前复制缓存会话提示词，以防跨轮累积。
- LongTermMemory 在抑制其记忆知识库自动检索之前执行获授权回忆。
  冻结的显式检索授权保持完整。
  LocalAgent 自动文档检索使用投影后的知识库列表，避免第二次朴素记忆知识库检索。
- LangRAG 的回退文本解码器现先处理 Unicode BOM 和有效 UTF-8，随后才做旧编码检测。
  原始知识库 185 个分块中有六个编码受损分块。
  公开来源重放使用 chardet 5.2.0 复现全部六处缺陷，修复后保留全部六份来源文本。
  GeneralParsers 在相同重放中保留全部六份文本。冻结的原始知识库保留。

`langrag-encoding-audit.json` 和 `langrag-decoder-replay.json` 含来源哈希及断言。
解析器重新摄入使用独立知识库及运行目录，保留本次校准不变。

重新摄入环境解析得到 chardet 7.7.0。
该版本下旧解码器及修复后解码器均保留全部 19 个来源会话。
使用 chardet 5.2.0 的固定版本重放证明解析器补丁的作用。
重新摄入验证新索引的文本完整性。
其 QA 分数也反映依赖及索引重建，故因果归因需要固定依赖重放。

独立重新摄入运行完成额外八次真实 Pipeline 调用。
其 185 个分块无编码缺陷且具有完整来源覆盖。
修正六处编码缺陷并裁剪首尾空白之后，其文本多重集与原始 185 个分块匹配。
原始文本多重集存在 19 个分块差异，包括尾部换行符。
严格 QA 从 4/8 变为 3/8。问题 q72 从正确书名变为 Unknown，
两次运行投递的十个分块中有九个相同。
两个实际模型输入仍包含书名及后续阅读段落。
观测到的答案变化需进一步分析读取器/上下文。
此次后续观察到文本完整性改善及较低 QA 分数。

隔离测试归档保持版本 0.2.2，SHA-256 为
`453a6f60095fc58e9300cd05e390660ca27801eed6d59af2bca15c328ff114c6`。
其唯一归档成员变更为 `parser.py`。
重新创建的插件环境还将 soupsieve 4.1 变为 4.1.1。
两个测试环境在后续运行期间均解析得到 chardet 7.7.0。
这些标识、按排名投递文本重叠、完整模型跟踪及不变的评判器配置保留于 `parser-reingestion/`。
两次运行的全部 40 次调用均有已验证投递跟踪。保留原始结果及原始知识库。

## Linux 验证

在开发主机上，从仓库根目录使用 Core 的源码树内 SDK 运行。

```sh
.venv/bin/python -m pytest \
  tests/unit_tests/test_preproc.py \
  tests/unit_tests/pipeline/test_prompt_system_context.py \
  tests/unit_tests/plugin/test_handler_actions.py \
  tests/unit_tests/agent/test_automatic_knowledge_selection.py \
  tests/unit_tests/agent/test_orchestrator_integration.py -q -rs

.venv/bin/python -m pytest tests/integration/plugin \
  --required-suite sdk_core -q -rs

python3 -m unittest discover -s tools/tests -p 'test_public*.py' -v

PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m unittest \
  discover -s tools/tests -p 'test_*.py' -q
```

针对性 Core 运行通过 186 项测试。必需 SDK/Core 套件通过全部 40 项选定测试，
13 项无关测试由其套件机制取消选择。
LangRAG 隔离套件通过 23 项测试，包括四个新增解码器回归。
LocalAgent 的 12 项受影响使用方测试在已发布 SDK 0.7.23 及源码树内 SDK 0.7.25 上通过。
LongTermMemory 的八项注入测试通过。
公开评估套件通过 50 项测试。完整工具套件在子进程 PATH 采用 Core virtualenv 时通过 251 项测试。
Ruff 0.14.14 通过完整 Core/tests/tools lint 检查及 826 个源码/工具文件的格式检查。
插件目录检查验证全部 44 个插件。

## 复现制品分析

这些命令使用已提交的观察结果，不执行 Provider 调用。
获取及实时执行命令见评估器 README。

```sh
python3 -m tools.evaluation.compare \
  --left dev-docs/evaluation/2026-11-16-calibration/combined-judged.json \
  --right dev-docs/evaluation/2026-11-16-calibration/powercontext-judged.json \
  --output /tmp/calibration-paired.json --seed 42 --bootstrap-samples 2000
```

`artifact-manifest.json` 记录 UTF-8/LF 规范化文件哈希及代码标识。
已评判文件保留完整模型请求、响应、答案及评判器决策。
无认证请求头。发布审查发现零 Core API 密钥及 DeepSeek 凭据匹配项。

## 扩展评估

1. 冻结覆盖全部十个 LoCoMo 会话的新校准选择。
   调优前预留最终问题选择。为每个分组记录回答策略、完整模型输入、失败及独立阶段成本。
2. 为 LongTermMemory 添加原生写入路径摄入，并测量提取、时间更新、矛盾及用户间隔离。
   继续以组合 Pipeline 作为主要官方插件分组。
3. 添加具有原始来源 ID 及已投递证据的排名检索适配器。
   运行提供标准证据的对照以诊断检索及读取器错误。
4. 应用两种冻结评判策略，并对分歧盲法审查。
   将标准答案冲突保留在版本化审查文件中，报告原始及裁决后的指标、分母和审查覆盖。
5. 运行预先声明的较大选择，随后在留出问题上比较针对性变更，例如父子扩展、混合检索或重排序。
6. 将共享结果契约扩展至固定的文档 QA 和 Parser 数据集。
   HotpotQA 或 MuSiQue 可以覆盖文档检索。
   原始 OmniDocBench 文档及官方标注可覆盖 OCR、表格及阅读顺序，
   随后使用相同 LangRAG 流水线进行下游 QA。

PDF/OCR 数据集实验及较大多会话集成运行仍待完成。
单独的 PowerContext 90.78% 声称仍需准确运行配置和制品以复现。
其 LoCoMo Plus 嵌入声明属于该数据集配置。
90.78% 声称所用嵌入仍未验证。
