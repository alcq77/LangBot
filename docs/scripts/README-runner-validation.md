# Runner 教程验证

安装本地 SDK 后，运行：

```bash
python scripts/verify-runner-tutorial.py
python scripts/verify-plugin-api-examples.py
npm test
npm run build
```

教程检查器会提取已发布的中文、英文和日文示例，检查代码及清单是否一致，并执行事件处理器，覆盖禁用回复、空输入、私聊/群聊消息和投递失败等场景。平台操作采用 Mock；这些测试不能证明实际外部消息送达。

官方 `plugins/Runner/RunnerDemo` 插件补充了多步操作、配置隔离、进度及错误示例。其 `scripts/smoke.py` 会安装构建好的插件包，并在本地 Host 上运行这些场景。测试时应使用相同修订版本的 SDK 和 Core。
