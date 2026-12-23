# QA 运行器测试夹具

确定性的 Runner 插件源码，用于 `langbot-skills` 探测以及后续浏览器发布验收用例。

安装后的 Runner ID 应为：

```text
plugin:qa/agent-runner/default
```

预期行为：

- 普通输入返回 `QA_RUNNER_OK:<input>`
- 包含 `stream` 的输入会流式输出数据片段，然后完成
- 包含 `fail` 的输入返回 `QA_RUNNER_CONTROLLED_FAILURE`
