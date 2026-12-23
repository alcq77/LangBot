# QA 插件冒烟测试

用于 LangBot 插件端到端（E2E）冒烟测试的本地测试夹具插件。

工具：

- `qa_echo(text)` 返回 `qa-plugin-smoke:<text>`。
- `qa_plugin_echo(text)` 返回 `qa-plugin-smoke:<text>`。
- `qa_plugin_sleep(seconds, text)` 最多等待 15 秒并返回 `qa-plugin-smoke:sleep:<seconds>:<text>`。
- `qa_plugin_fail(text)` 抛出包含 `text` 的确定性错误。
