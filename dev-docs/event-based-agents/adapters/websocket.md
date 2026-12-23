# 浏览器活动提示投递

`adapters/websocket/` 和 `adapters/web_page_bot/` 保留已保存的 `websocket` 和
`web_page_bot` ID，复用已冻结的浏览器传输机制。发现流程选择这些清单，
原有 Core 旧格式到 EBA 的桥接仍负责入站事件转换。
这只是出站进度变化，不声称已完成整体 EBA 迁移。

仅 Host 可用的可选 `reply_progress` 钩子发送：

```json
{"type":"activity","session_type":"person","data":{"content":"Searching docs","timestamp":"...","is_final":false}}
```

帧根据可信部署作用域、流水线、聊天类型及具体浏览器会话隔离。
连接队列已满时跳过进度提示，而不是淘汰回复。不会分配消息 ID、历史记录、流索引或完成信号。
页面机器人委托给绑定其工作区的 WebSocket 适配器。
调试聊天和嵌入组件在独立的实时状态区域渲染文本；
收到答案、重置、断开或切换会话时清除该区域，提示有效期为 30 秒。
旧客户端忽略新事件。不增加 Workspace/Execution API 操作。

验证（2026-12-03）：Linux 单元/传输隔离及发现测试、既有浏览器附件/会话回归、
客户端单元测试，以及使用模拟 WebSocket 帧的 Chromium 界面测试。
这些并非真实平台或独立 Plugin Runtime 验收。本地用户服务仍保持停止。

候选基线：`010c5b732`（`feat/workflow`）；使用该检出目录中的 Core 和 SDK 源码，
在隔离 Docker 容器内运行 Linux Python 3.12 和 Chromium。
广泛的平台/API 测试运行覆盖 1,622 个用例：最初 1,615 个通过、6 个失败及 1 个已有用例跳过。
修正发现元数据断言以及一个 Slack HTTP 测试对外部 DNS 的依赖后，受影响套件的全部 94 个用例随后通过。
前端：273 个单元测试、生产构建及 3 个 Chromium 测试通过。
`tests.manual.workflow_smoke` 对临时 Core 数据库通过（签名 HTTP 及 OneBot/工作流协议路径）。
浏览器测试使用模拟帧，并非真实 LLM 或外部平台。

命令：

```sh
uv run --no-sync pytest tests/unit_tests/platform tests/unit_tests/test_pipeline_activity.py tests/unit_tests/workflow/test_activity.py tests/unit_tests/api/service/test_cli_diagnostics.py tests/unit_tests/api/test_websocket_chat_uow.py tests/integration/api/test_application_resources.py -q
uv run --no-sync pytest tests/unit_tests/platform/test_omni_mainline_parity.py tests/unit_tests/platform/test_slack_media.py -q
uv run --no-sync python -m tests.manual.workflow_smoke
uv run --no-sync python scripts/check_module_graph.py
# web/:
pnpm test:unit
pnpm build
pnpm exec playwright test tests/e2e/activity-progress.spec.ts tests/e2e/debug-socket-ownership.spec.ts
```
