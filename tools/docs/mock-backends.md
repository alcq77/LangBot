# 确定性模型故障

在 pytest 中，`backend = mock_llm()` 提供下面随附的模型场景。使用 `mock_llm({'embed': {'kind': 'embedding', 'vector': [0.1, 0.2, 0.3]}})` 获得确定性向量。
响应对每个输入重复指定向量。使用 1–4096 个有限 float32 值。请求维度必须与向量长度匹配。恢复计数器及请求日志使用独立服务器隔离。

通过 `backend.records(expected=2, scope='retry', timeout=2)` 读取实际尝试。
等待至少两个已完成处理器，并返回**全部**匹配行。断言准确序列，包括任何额外重试。
未达到数量时抛出 `TimeoutError`；日志写入失败时抛出原始 I/O 错误。

在 [fixture 模式](regression.md) 中，将扁平补丁或 `{"config":{"fail_first_n":1},"reset_request_count":false}` POST 至 `/__qa/config`。
默认成功修改会重置计数器与请求历史。未知控件及无效值返回 HTTP 400，且保留配置与历史。无效聊天请求不消耗配置的失败次数。

使用 Python 3.11 或更高版本运行测试后端：

```sh
python -m tools.runners.mock_llm --port 18080 --record /tmp/mock-requests.jsonl
```

将 LangBot OpenAI 兼容服务商指向 `http://127.0.0.1:18080/v1`，并选择以下模型。默认 `mock-chat`、`mock-embedding`、工具及冒烟模型保留既有行为。`GET /v1/models` 列出全部模型。

| 模型 | 注入行为 |
| --- | --- |
| `mock-stream-disconnect` | 发送两个 SSE 块，然后关闭未完成的 HTTP 分块响应。需要流式。 |
| `mock-stream-stall` | 第二个 SSE 块后暂停两秒，再结束。需要流式。 |
| `mock-recover-503` | 范围内首个请求返回 503，此后返回 `LANGBOT_RECOVERY_OK`。 |
| `mock-recover-stream-disconnect` | 断开范围内首个流；后续流以 `LANGBOT_STREAM_RECOVERY_OK` 完成。 |
| `mock-embedding-429`、`mock-embedding-503` | 返回指定 HTTP 错误。 |
| `mock-embedding-timeout` | 等待两秒再响应。客户端超时设为低于两秒即可观察到超时。 |
| `mock-embedding-wrong-count` | 省略最后输入的向量，单输入时返回空结果。 |
| `mock-embedding-wrong-dimension` | 返回少一维的向量；若请求一维则返回二维。支持 float 及 base64 编码。 |
| `mock-embedding-recover-503` | 范围内首个嵌入请求返回 503，之后返回正常向量。 |

每日工具恢复模型在推进前验证返回的工具结果。
`mock-daily-empty-rag-chat` 拒绝在模型消息的任何位置出现任一配置的知识哨兵。
Token 散列嵌入验证协议与检索链路，不评估语义模型质量。

## 隔离恢复尝试

为每个运行/用例/会话分配唯一范围，例如 `run17.rag.group3`。在 LangBot 模型高级参数中设置：

```json
{"extra_body": {"mock_scope": "run17.rag.group3"}}
```

Core LiteLLM 请求器在聊天及嵌入请求中均将其转发为顶层 `mock_scope`。
使用该模型的每个会话共享模型级值：为每个范围使用独立模型配置，或在当前用户消息中使用标记
`LB_MOCK_SCOPE=run17.rag.group3`。
旧聊天历史中的标记被忽略。嵌入输入字符串也支持标记，但会改变散列向量；嵌入测试优先使用 `extra_body`。
显式 `mock_scope` 覆盖标记。ID 接受 1–128 个 ASCII 字母、数字及 `_.:-`。
范围是测试关联 ID，不是租户授权。

为直接验证同一契约，运行此请求两次；第一次返回 503，第二次返回恢复消息：

```sh
curl -i http://127.0.0.1:18080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"mock-recover-503","mock_scope":"run17.direct","messages":[{"role":"user","content":"hello"}]}'
```

计数器按端点、模型名称及范围隔离。
每个通过验证的请求（包括 SDK 重试）消耗一次尝试；工具步骤仍遵循实际工具历史。
SDK 重试可能在一次产品调用内消耗故障与恢复；即便模型高级参数设为 `max_retries: 0` 和 `num_retries: 0`，当前 Core 嵌入路径仍重试 503。
使用永久错误模型断言可见错误，并针对恢复场景检查已记录尝试。因提示词/工具/输入验证被拒绝的请求不消耗尝试。

排空场景请求后释放其全部计数器：

```sh
curl -X DELETE http://127.0.0.1:18080/_mock/scopes/run17.rag.group3
```

响应报告释放数量。复用已释放范围会重启其故障序列。
空闲计数器一小时后过期；达到 2,048 个保留计数器时，新范围收到 400，直到计数器释放或过期。现有范围继续正常工作。
后端无认证，默认绑定回环；只在测试环境使用。

## 配置并验证故障

自定义 `--scenarios` JSON 可以设置 `status`、`delay_seconds`、
`chunk_delay_seconds`、`disconnect_after_chunks`，或成对的 `stall_after_chunks` / `stall_seconds`。
延迟限制为 0–60 秒；第一个角色数据块计入流位置。
添加 `recover_after: N` 使控件仅适用于每个范围的前 N 次请求（1–100）。
嵌入场景使用 `kind: "embedding"`，可选
`embedding_fault: "count"` 或 `"dimension"`。

对于可重试的 HTTP 错误，设置 `status` 为 429 或 503，`retry_after` 为非负整数。
错误的 `Retry-After` 头部携带该秒数。恢复后的响应省略该头部。

若要在 SSE 事件内部截断流，将 `truncate_after_bytes` 设为正整数。
偏移从第一个 `data: ` 前缀开始计数 UTF-8 字节，包括 SSE 分隔符，不包括 HTTP 分块帧。
例如以下 `--scenarios` 文件在 12 个字节 SSE 数据后截断第一个 JSON 对象。
客户端收到该前缀及不完整 HTTP 分块响应。限制值达到或超过完整流长度时允许正常完成。

```json
{"partial": {"steps": [{"content": "hello"}], "truncate_after_bytes": 12}}
```

每个已完成处理器将请求、范围、尝试（用于恢复）、HTTP 状态、实际 `faults` 及 `response_complete` 追加至 JSONL 记录。
延迟包含实际测得经过时间。刻意断流记录其数据块数及 `injected_disconnect`；由客户端导致的套接字错误记录 `disconnected`。
`response` 包含计划的聊天消息或嵌入载荷；`response_complete` 报告服务器是否成功写完，不代表客户端是否收到。还需核对客户端结果。
从未到达的已配置流位置不会产生注入事件，不能计为成功故障测试。记录包含请求体；使用测试数据。

无须安装 LangBot 依赖即可运行 HTTP 测试：

```sh
python -m unittest discover -s tools/tests -p 'test_mock*.py' -v
```
