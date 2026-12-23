# MCP Stdio 测试

验证 MCP 服务创建、工具发现及本地 Agent 工具调用时，参考本文档。

## 最小测试数据

使用自带测试服务：

```text
fixtures/mcp/qa_mcp_echo_server.py
```

其暴露一个工具：

```text
qa_mcp_echo(text: str) -> str
```

预期工具结果：

```text
qa_mcp_echo:<input>
```

旧版测试数据曾使用可见名称 `qa_echo`，与 `qa-plugin-smoke` 插件工具产生冲突。
现在采用唯一名称 `qa_mcp_echo`。如果运行仍返回插件哨兵标记：

```text
qa-plugin-smoke:<input>
```

则证明运行使用了插件工具或过期 MCP 注册，而非当前 MCP 测试数据。
先刷新 MCP 服务/工具注册，再将结果视为 MCP 覆盖证据。

## 浏览器流程

1. 打开 `LANGBOT_FRONTEND_URL`。
2. 进入 `MCP Servers`（MCP 服务）。
3. 新建 MCP 服务。
4. 将模式设为 `Stdio`。
5. 分别填写命令及各参数：
   - 命令：`python`
   - 参数 1：`fixtures/mcp/qa_mcp_echo_server.py` 的绝对路径
6. 点击 `Test`（测试）。
7. 提交服务。
8. 确认服务页面显示 `Tools: 1` 及 `qa_mcp_echo`。

不要将 `python ...` 作为一个字符串粘贴到命令字段。LangBot 分别存储 `command` 和 `args`。

## 工具发现检查

- UI：MCP 详情页显示已连接及 `qa_mcp_echo`。
- API 诊断：`GET /api/v1/mcp/servers` 显示 `runtime_info.status=connected`。
- API 诊断：`GET /api/v1/tools` 包含 `qa_mcp_echo`。

## 独立于服务商的测试数据检查

将问题归咎 Local Agent 或模型服务商之前，先使用此诊断：

```bash
node scripts/e2e/mcp-stdio-fixture.mjs
```

它直接启动自带的 stdio 服务，通过 MCP 列出工具并调用 `qa_mcp_echo`，不调用 LangBot 模型。
通过证明测试数据和 MCP stdio 帧格式可用，但不证明有服务商支持的 Local Agent 工具循环正常。

## LangBot 运行时注册检查

直接测试数据检查通过，但 LangBot 仍列出旧工具名称，或已保存 MCP 服务可能过时时，使用以下诊断：

```bash
node scripts/e2e/mcp-stdio-register.mjs
```

该诊断通过已认证 WebUI 会话以 upsert 方式更新 `qa-local-stdio`，使其指向自带的
`qa_mcp_echo_server.py`，随后检查 `/api/v1/tools` 与 MCP 运行时信息。
通过证明在不涉及任何模型服务商之前，LangBot 已刷新保存的服务并暴露 `qa_mcp_echo`。
它还将解析后的服务 UUID 写入 `skills/.env.local` 中的 `LANGBOT_MCP_QA_STDIO_SERVER_UUID`；
流水线扩展绑定使用此 UUID，而不是可读服务名称。

## 本地 Agent 工具调用检查

必需的发布用例准备并使用专用 QA 假服务商流水线，使 Host、LocalAgent、MCP 发现、
函数调用转换、工具执行及结果返回路径具备确定性。
真实模型忽略工具指令时，不得报告为 MCP 桥接失败。

1. 运行 `node scripts/e2e/ensure-fake-provider-pipeline.mjs --write-env`。
2. 打开 `LANGBOT_FAKE_PROVIDER_PIPELINE_URL`。
3. 确认 `Extensions`（扩展）允许 MCP 服务，或所有 MCP 服务已启用。
4. 确认流水线使用插件化的 `langbot-team/LocalAgent` Runner。
5. 打开 `Debug Chat`（调试聊天）。
6. 提问：

```text
Call the qa_mcp_echo tool with exactly this text: mcp-ok-local-agent. Return only the tool result.
```

当机器人回复包含以下内容时判定通过：

```text
qa_mcp_echo:mcp-ok-local-agent
```

机器人返回以下内容时，不要将用例计作通过：

```text
qa-plugin-smoke:mcp-ok-local-agent
```

这证明调用的是插件工具，而非 MCP 服务。

如果服务商仅在提供工具时返回 `model_not_found` 或 `no available channel`，
先切换至已知可正常调用函数的模型，再诊断 MCP 或本地 Agent。
此失败表示所选模型路由不适用于所请求的工具调用结构。

验证特定模型路由时，单独运行真实服务商工具冒烟测试。
它除 LangBot 路径外还衡量服务商的工具使用行为，因此不是确定性的发布门禁。
