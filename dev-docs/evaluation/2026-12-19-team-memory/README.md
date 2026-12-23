# Agent Team 项目记忆校准

两个读取方均在 Alpha 中返回两项准确吉祥物代码，并在 Beta 中返回 UNKNOWN。
这是包含三个问题的合成集成检查，不衡量通用召回质量，也不证明成本优势。

## 冻结输入

- [数据集](../../../tools/evaluation/datasets/team_memory_v1.json) 包含虚构的一方记录、种子 42、两个历史事实、三个按序问题及独立评分参考。遵循仓库许可证。[加载器](../../../tools/evaluation/team_memory.py) 检查其规范 SHA-256。无须外部语料或生成式评判模型。
- 使用包含本报告的提交中的 Core 及 SDK 源码。基线为 `397c5c979626062c1f30ef302e6e22c3d290e785`。
  仓库内 SDK 为 0.7.37。同一检出版本的源码包包括 AgentTeam 1.0.0、CodexAgent 0.1.25、LongTermMemory 0.2.14 和 PowerContext 0.1.4。仅版本字符串无法标识这些开发源码。
- Codex CLI 0.177.4 使用已有账户、`gpt-6.3-astra`、low 推理强度、全新会话线程、禁用原生记忆、只读本地沙箱及 LangBot stdio MCP 桥。只有隔离测试 Runner 预设批准获取及绑定分配的 Box，并调用其获授权工具。
  每次运行 CLI 超时 145 秒，未设置额外 token 上限或采样控件。
- 单一本地 ONNX Runtime 1.32.0 服务在 CPU 上运行 all-MiniLM-L6-v2，384 维，单位归一化。模型 SHA-256 为 `4f148ba8ae9c2c7fbee4af2b132db8d06c6a6545b47fc83bbb98c3d22b8393e6`。
  LongTermMemory 使用 Chroma 1.5.9 向量检索。PowerContext Server 1.6.3 使用 SQLite 及显式向量搜索。两者请求同一问题，且最多两个命中。关闭自动召回及额外 Source 捕获。
- Writer 通过已安装插件保存两条按序记录。每个 Reader 在新的任务卡中接收一个问题，拥有自己的 Docker Box，不接收历史交接；仅项目及插件配置决定访问权限。任务输入检查排除两项代码。精确评分去除首尾空白，并保留大小写及标点。

## 观察结果

| 用例 | LongTermMemory，秒 | PowerContext，秒 | 两组结果 |
| --- | ---: | ---: | --- |
| 设置 | 43.67 | 40.05 | 两次写入 |
| alpha-spring | 33.73 | 40.14 | 春季排首位，正确 |
| alpha-winter | 40.81 | 37.65 | 冬季排首位，正确 |
| beta-spring | 46.20 | 34.39 | 无命中，UNKNOWN |

有序命中、散列引用、CLI 跟踪摘要、回复、耗时及用量参见 [LongTermMemory](ltm.json) 和 [PowerContext](pc.json)。
历史索引自零开始。另一项目导致一次带过滤条件的 Chroma 查询。
PowerContext 在未绑定 Scope 处停止，没有创建 Scope 或嵌入问题。每个正向查询均恰好到达向量服务一次。
两组并发执行。耗时包含分发。

包含设置在内，CLI 分别记录至少 203,285 与 216,423 个 token。
汇总中每个响应 ID 仅计一次，包括缓存输入。最终回答用量缺失。
排除嵌入计算及失败的设置尝试。无法推导完整成本、节省或排名。

## 失败尝试与校准控制

1. 初始测试数据在事件处理器目录查找只用于 Agent 的 Runner。两组都在分发前停止。测试数据现在使用官方 Agent Runner ID。
2. 两组首个真实 Writer 均报告无交互审批下 Box 获取受阻。任务卡完成，但未保存任何内容。测试只授予上述三个 MCP 操作权限，仍将最终答案与终态分别检查。
3. 在独立随机名称验收测试中，两组各通过四个任务卡。新 Reader 发现 Writer 的文件为 ABSENT，但调用工具后返回随机名称。第二个项目返回 UNKNOWN。
   启用自动召回后，每个 Reader 收到一次事实，无须工具调用即可返回准确名称。每插件自动上下文预算为 1,200 个 UTF-8 字节，含其包装内容。
   各后端八卡确定性测试集还覆盖相反组合、撤销及私有任务卡。
4. 两组初始样本 Writer 将全面禁止 exec 解释为禁止 CLI 自身 MCP 调用包装器。均未保存记录。提问前两次尝试均舍弃。
   提示词现在允许工具包装器并禁止 shell 命令。上表仅含全新成对运行。设置失败与评分答案区分。

## 复现

使用私有测试账户与隔离 Linux 检出版本。真实测试调用计量收费的模型。
提供具备缓存 `python:3.12-alpine` 镜像的 Docker、协调一致的 Core 及 SDK 开发环境、缓存的 Chroma ONNX 权重，以及专用已认证 Codex CLI。
使用一次性 PowerContext 数据目录。测试数据检查已安装 HTTPX 的兼容性，仅在离线测试归档中省略该依赖。此暂存步骤不改变生产 manifest。

从空私有目录启动嵌入服务，并将本检出版本加入 PYTHONPATH。测试期间保持该命令运行。

```sh
python -m tools.evaluation.team_memory_embeddings
```

在另一终端启动独立 PowerContext 服务，使用其自身空 HOME 及 XDG 目录。不要允许其他用户访问任一监听器。

```sh
export POWERCONTEXT_SERVER_DATABASE_KIND=sqlite
export POWERCONTEXT_SERVER_INFERENCE_EMBEDDING_MODEL=openai:all-MiniLM-L6-v2
export POWERCONTEXT_SERVER_INFERENCE_EMBEDDING_BASE_URL=http://127.0.0.1:15989/pc/v1
export POWERCONTEXT_SERVER_INFERENCE_EMBEDDING_DIMENSION=384
export POWERCONTEXT_SERVER_INFERENCE_EMBEDDING_SEND_DIMENSIONS=false
export POWERCONTEXT_SERVER_INFERENCE_EMBEDDING_PROFILE_ID=openai-all-minilm-l6-v2-384-unit-v1
powercontext server run --host 127.0.0.1 --port 15988 --no-env-file
```

从检出目录运行下列命令：

```sh
python -m unittest tools.tests.test_public_evaluation_team_memory
export LANGBOT_PERMISSION_E2E=1 POWERCONTEXT_TEST_SERVER_URL=http://127.0.0.1:15988
export LANGBOT_TEAM_LIVE=1
LANGBOT_TEAM_SCENARIO=acceptance python -m pytest -s tests/manual/agent_team_live.py
LANGBOT_TEAM_SCENARIO=sample python -m pytest -s tests/manual/agent_team_live.py
python -m tools.evaluation.team_memory_report "$INSTANCE" "$TEST_TRACE_DAY" "$EMBED_LOG" "$OUT_JSON"
```

每个样本实例重复最后一个命令。使用打印的 PERMISSION_E2E_ARTIFACTS 目录、测试 CLI 会话日期目录、嵌入服务的 embedding-calls.jsonl 及全新输出路径。
读取者匹配每个已完成测试运行的确切 CLI 会话 UUID。原始会话、API 配置及数据库保持私有。
独立确定性测试集为 `tests/manual/agent_team_memory.py`，使用 Chroma 的固定嵌入测试数据。

测试工具在分发前保存未知状态的提交回执，并按任务卡保存最终回执。
中断后，在采取任何操作之前检查原始任务卡、调度、运行及后端。
对完整实验组重新执行报告，不重新分发。
对于不完整组，保留原制品，在协调之后于新项目中使用 `-k ltm` 或 `-k powercontext` 重复整个受影响组。
绝不要向不确定历史中追加新写入。
