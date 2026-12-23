# Issue #3438 第三阶段：故障注入及格式错误的文档

此候选包含 Core 文档交接及真实模拟后端 HTTP 调用测试，但**解析器/分块器及 HTTP 放大验收尚未完成**。
随后在沙箱外运行确认 429 和 503 存在隐藏的嵌入重试放大。
此工作树修复 requester 并添加针对性回归测试；模拟实现及真实 HTTP 测试文件不变。
对于未经确认的缺陷或环境限制，不使用严格 xfail。

候选：`b28156ec6f122322635f12532428f6475aff4166`，分支 `qa/issue-3438-phase3`。
Linux、Python 3.14.10、提供的 `.venv`、源码树内 SDK。
未使用真实 Provider 凭据、外部数据库或客户数据。

## 候选实际实现的内容

此处不存在 `tools/entrypoints/mock_llm.py` 和 `tools/mock-backends.md`。
当前 CLI 为 `tools/runners/mock_llm.py`，实现为 `tools/base/fake_llm.py`，
文档为 `tools/docs/mock-backends.md`。

Core 的 `src/langbot/pkg/rag/` 不包含 PDF/Markdown/HTML/EPUB/CSV/纯文本提取器、编码检测器或文档分块器。
在 `knowledge/kbmgr.py::_store_file_task` 中，Core 加载字节并将其传至 `plugin_connector.call_parser`；
`_ingest_document` 将解析器结果及存储句柄传至引擎。ZIP 解压由 Core 持有。
此检出版本缺少 `plugins/KnowledgeEngine/` 目录（实际上整个 `plugins/` 树均无）。
已安装的第三方解码库不构成 LangBot 解析器实现。
解析器/分块器测试需要候选插件源码及自身依赖；
未将无关的 `/tmp` 检出版本作为此候选的替代。

## 新增测试

`tests/unit_tests/rag/test_rag_edge_files_hypothesis.py`：

- 十六个固定文件：空/截断/损坏 PDF、零字节文本、UTF-8 BOM、UTF-16、GBK、Shift-JIS CSV、
  混合编码 Markdown、NUL、UTF-8 代理字符字节、2,000 个嵌套未闭合 HTML 标签、
  形式错误 HTML、65,537 字节无断行、截断 EPUB 和空 EPUB ZIP。
- 三十个确定性 Hypothesis 示例将任意有界字节跨真实 Core 解析器 RPC 边界交接，
  随后摄入独立哨兵文档。断言字节未变、解析器结果彼此独立及活跃任务状态已清除。
- 相同十六个文件覆盖解析器 RPC 的 `ValueError`：异常传播，不再调用引擎，
  恢复上传保留，状态变为中断。此特意模拟不确定 RPC 结果，
  与 `tests/integration/persistence/test_rag_interrupted_ingestion.py` 一致。
- 二十五个确定性格式错误 ZIP 示例调用 Core 真实 ZIP 读取器，断言 `BadZipFile`、上传清理且无提取对象。
  独立成功 ZIP 用例通过真实线程卸载检查不同的解压字节。
- 对缺失真实解析器/分块器源码显式跳过验收。
  语料及交接测试**不能**证明解码正确、有效 UTF-8 输出、有界分块、资源限制、
  解析器终止或解析器临时文件清理。存储、RPC 及状态协作者为 Mock，不是持久化验收。

`tests/unit_tests/provider/test_mock_llm_fault_amplification.py`：

- 使用 `--host 127.0.0.1 --port 0 --state-file`、自定义 `--scenarios` JSON
  及 JSONL `--record` 启动真实 CLI 子进程。退出时清理进程。
- 覆盖 Core RuntimeProvider → LiteLLMRequester → LiteLLM → HTTP。
  统计永久 429/503 及可恢复 429/503 的记录请求，涵盖流式及非流式：
  零重试允许一次请求，两次重试允许三次；第二次尝试恢复恰好使用两次。
- 永久/可恢复 SSE 断开及自定义第三分块断开和 300 ms 停滞：
  一旦出现部分进度，五次配置重试也必须只产生一次线路尝试，且无最终成功分块。
- 嵌入 429/503 的两种重试选项均为零时，必须产生一次线路尝试。
  沙箱外运行确认修复前每种状态产生三次线路请求（预期一次）。
  这些断言保持不变，供修复后验收。
- 四个无套接字检查覆盖真实 SSE 写入器及恢复计数器/JSONL 方法。
  这些仅证明帧及计数器行为，而非客户端重试。

## 发现及限制

| 项目 | 证据 / 确切边界 | 状态 |
| --- | --- | --- |
| 无解析器及分块器源码 | 无 `plugins/` 树；`kbmgr.py::_store_file_task` 通过 `call_parser` 委托 | 缺少验收依赖，非解析器缺陷 |
| 环回套接字被拒绝 | CLI 在 `socket.socket()` 中以 `PermissionError: [Errno 1] Operation not permitted` 启动失败 | 全部 16 项 HTTP 测试显式跳过；无重试风暴结论 |
| ZIP 线程卸载在沙箱内不能完成 | 即使 `timeout 4s .venv/bin/python -c 'import asyncio; print(asyncio.run(asyncio.to_thread(lambda: 1)), flush=True)'` 也以 124 退出；线程完成需要事件循环套接字唤醒 | 套接字权限检查后跳过成功 ZIP 用例；格式错误 ZIP 用例无需卸载即可运行 |
| 嵌入零重试行为 | 用户报告沙箱外的 429 和 503 测试均以 `zero retry configuration produced 3 HTTP attempts (assert 3 == 1)` 失败 | 已确认缺陷；requester 已修复，仍需修复后环回验收 |
| 不可注入部分 SSE 事件 | `fake_llm.py::Handler.stream_response` 在检查 `disconnect_after_chunks` 前写入完整 `data: ...\n\n` 事件 | 缺口：可在事件间截断答案/工具参数，无法在帧内截断 JSON/UTF-8/事件字节 |
| 无 Retry-After 行为 | `Handler.json_response` / 场景控制不提供可配置响应头 | 缺口：429/503 确定性；未测试 Retry-After 节奏 |
| 无 IM 重复投递 | 此服务器暴露模型/嵌入 HTTP 端点，而非 IM 入口或投递确认 | 需要平台事件重放及投递接收端；仅重复 LLM 请求不能证明 IM 去重 |

如 `tools/docs/mock-backends.md` 已描述，不可达的配置流位置不会产生故障；
测试检查实际 `faults`，而非将配置计为故障注入。
首个角色事件计作流分块一。
单独的服务器 `response_complete` 记录无法证明客户端消费。

## 已确认的嵌入重试缺陷及修复

Chat 调用在 Host 持有重试预算时通过 `num_retries=0` / `max_retries=0` 抑制嵌套重试，
池化 OpenAI 客户端构造时使用 `max_retries=0`。
嵌入没有 Host `CallState` 重试循环。
它们曾使用 `_build_common_args(..., include_retry_params=False)` 并直接调用 `aembedding(**args)`，
省略 requester 配置的重试默认值。
即使调用参数内显式为零也不足：已安装 LiteLLM `OpenAIChatCompletion.embedding`
计算 `max_retries or litellm.DEFAULT_MAX_RETRIES`，将零转换为二，
随后将该默认值赋给提供的 SDK 客户端 `max_retries`。
这造成一次初始请求加两次隐藏重试。
仅转发零重试 SDK 客户端仍允许该赋值重新引入缺陷。

`invoke_embedding` 现在于模型和调用参数之前转发 requester 重试设置（每个键内调用参数优先）。
对于解析出的 OpenAI 路由，`max_retries` 选择 SDK 预算，回退至 `num_retries`，再回退至零。
它使用 LiteLLM 客户端工厂保留凭据解析、TLS/会话设置及缓存传输所有权。
请求局部 facade 吸收 LiteLLM 的重试设置赋值，同时将 `post` 和 `embeddings` 委托给所配置 SDK 客户端。
调用方提供的 OpenAI 客户端通过 `with_options(max_retries=...)` 复制；
传输仍共享，原客户端不变。
其他 Provider 保留原生 LiteLLM 路由及客户端，包括既有 `ollama_chat` 到 `ollama` 的嵌入回退。
不修改全局 LiteLLM 重试默认值。

`tests/unit_tests/provider/test_embedding_retry_forwarding.py` 覆盖零及非零预算、
requester/模型/调用优先级、转发及 facade 行为，以及原生 Ollama/Cohere 路由。
六个用例通过 `httpx.MockTransport` 执行真实 LiteLLM OpenAI 嵌入适配器和 OpenAI SDK：
200、429 及 503，各使用默认和显式 float 编码。
断言一次传输调用、正常向量提取，以及调用方持有的五次重试客户端保持不变，而请求使用零重试。
执行器分派和 SDK 平台检测线程卸载仅在这些无套接字测试中绕过；
真实 HTTP 测试仍为完整链路验收路径。

## 验证

使用本地 LiteLLM 成本映射以防导入时网络查询：

```sh
LITELLM_LOCAL_MODEL_COST_MAP=True timeout 29s .venv/bin/pytest \
  tests/unit_tests/rag/test_rag_edge_files_hypothesis.py \
  tests/unit_tests/provider/test_mock_llm_fault_amplification.py -q --tb=short

.venv/bin/ruff check \
  tests/unit_tests/rag/test_rag_edge_files_hypothesis.py \
  tests/unit_tests/provider/test_mock_llm_fault_amplification.py
.venv/bin/ruff format --check \
  tests/unit_tests/rag/test_rag_edge_files_hypothesis.py \
  tests/unit_tests/provider/test_mock_llm_fault_amplification.py
```

原始修复前沙箱结果：**38 项通过、18 项跳过、14 条依赖警告，耗时 6.48 秒**。
Ruff 检查通过；格式检查报告两个文件已格式化。
18 项跳过包括 16 项 HTTP 用例、一项 ZIP 卸载用例和一项缺插件验收用例。
跳过是未经验证的验收，而不是通过。
完整解析器/分块器验收需要候选插件源码；HTTP 验收需要允许环回套接字的 Linux 测试运行器。

相同候选 SHA 加工作树变更的修复后验证（Linux、Python 3.14.10、提供的 `.venv`、源码树内 SDK）：

```sh
LITELLM_LOCAL_MODEL_COST_MAP=True .venv/bin/pytest \
  tests/unit_tests/provider/test_embedding_retry_forwarding.py \
  tests/unit_tests/provider/test_litellmchat.py::TestInvokeEmbedding \
  tests/unit_tests/provider/test_mock_llm_fault_amplification.py -q --tb=short

LITELLM_LOCAL_MODEL_COST_MAP=True timeout --signal=INT --kill-after=5s 45s \
  .venv/bin/pytest tests/unit_tests/provider/ -q --tb=short

.venv/bin/ruff check src/langbot/pkg/provider/modelmgr/requesters/litellmchat.py \
  tests/unit_tests/provider/test_embedding_retry_forwarding.py
.venv/bin/ruff format --check src/langbot/pkg/provider/modelmgr/requesters/litellmchat.py \
  tests/unit_tests/provider/test_embedding_retry_forwarding.py
.venv/bin/python scripts/gates/check_module_graph.py
```

- 针对性结果：**19 项通过、16 项跳过、14 条警告，耗时 6.26 秒**。
  全部 14 个新增回归用例通过，已有基础嵌入用例和四个无套接字模拟后端用例也通过。
  因禁止环回套接字，16 个真实 HTTP 用例均跳过；修复后完整 HTTP 验收未经验证。
- 完整 Provider 运行：**收集 877 项，前两项测试通过，随后停滞**于
  `requesters/test_nvidiachatcmpl.py::test_nvidia_provider_routes_through_litellm`。
  原始无界命令被中断。有界重试超过 45 秒及 5 秒中断宽限期，
  强制终止后以 **137** 退出。未声称有完整套件摘要或全套件通过。
  隔离重跑复现停滞；8 秒 faulthandler 转储显示空闲执行器 worker 及事件循环等待于 `selectors.select`，
  与沙箱阻塞的线程完成唤醒一致。这是已有 Chat 路径测试，发生在到达嵌入回归用例之前。
- Ruff lint 通过；格式检查：**2 个文件已格式化**。
  Ruff 适用于两个涉及的 Python 文件；此 Markdown 报告不在范围内。
- 模块图关卡和 `git diff --check` 通过。

真实 HTTP 测试文件保持不变（SHA-256
`15f83bddac5661bd166e50c90569e8481868e2f1ba42a8ee75a9b3cb40703720`）。
声称完整验收前，应在此沙箱之外运行全部 16 个 HTTP 用例和完整 Provider 套件。
上述解析器/分块器限制不变。
