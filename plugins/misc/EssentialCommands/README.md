# EssentialCommands

> **已弃用。** 已由 LangBot 内置系统命令替代（需要较新版 LangBot Core）。在较新版 Core 中，请卸载本插件；升级检查会提供卸载选项。

Essential commands 此前内置于 LangBot，提供如下命令：

- `!cmd` - 显示所有已注册命令
- `!help` - 显示命令的帮助信息
- `!reset` - 重置当前会话
- `!version` - 显示 LangBot 版本
- `!func` - 显示所有可用 LLM 工具
- `!plugin` - 显示所有已加载插件

本插件移除了此前 LangBot 中的部分命令。如果需要这些命令，请提交 issue。

<a id="shared-runtime"></a>

## 共享运行时

本版本声明 `shared-runtime-v1` / `stateless-v1`：每次调用时解析所配置的语言，插件不在进程内存中保留租户状态。详情和已知限制参见 [SHARED_RUNTIME.md](SHARED_RUNTIME.md)。这并不表示已获得认证。
