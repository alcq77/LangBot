<div align="center">

<h1>LangBot Plugin Infra</h1>

<p>为 <a href="https://github.com/langbot-app/LangBot">LangBot</a> 提供插件 SDK、CLI、插件运行时与 Box 代码沙箱运行时。</p>

[![PyPI](https://img.shields.io/pypi/v/langbot-plugin)](https://pypi.org/project/langbot-plugin/)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-Apache--2.0-green.svg)](LICENSE)

中文译文 / [简体中文](README_CN.md)

[文档](https://langbot.app/docs/zh/plugin/dev/tutor) ·
[插件市场](https://space.langbot.app) ·
[LangBot](https://github.com/langbot-app/LangBot)

</div>

## 简介

此包是支撑 LangBot **插件系统**与**代码沙箱**的共享基础设施，源码位于 LangBot 仓库的
[`sdk/`](https://github.com/langbot-app/LangBot/tree/master/sdk) 目录，以单一的
[`langbot-plugin`](https://pypi.org/project/langbot-plugin/) 包发布到 PyPI，包含三部分：

- **插件 SDK 与 CLI**（`lbp`）—— 插件开发的 Python API、基类，以及用于脚手架、
  构建、调试和发布插件的 `lbp` 命令。
- **插件运行时**（`lbp rt`）—— 负责发现、安装并运行插件的宿主进程，通过 stdio
  或 WebSocket 与 LangBot 通信。
- **Box 运行时**（`lbp box`）—— 支撑 LangBot Box 子系统的代码沙箱服务，通过
  Docker / nsjail / E2B 后端执行不受信任的代码；另提供仅供可信本地开发显式启用、
  不具备沙箱隔离能力的 `host` 后端。

LangBot 通过 `pyproject.toml` 中固定的 `langbot-plugin==<x.y.z>` 依赖此包；
版本号以 `sdk/pyproject.toml` 为准。

> **运行时**组件（`src/langbot_plugin/runtime/`）单独采用 **AGPL** 许可证，
> 其余部分采用 **Apache 2.0**，详见
> [`src/langbot_plugin/runtime/README.md`](src/langbot_plugin/runtime/README.md)。

## 安装

```bash
pip install langbot-plugin
# or, recommended
uv tool install langbot-plugin

lbp --help
```

## CLI 速览

| 命令 | 作用 |
| --- | --- |
| `lbp init <name>` | 初始化一个插件项目 |
| `lbp comp <Type>` | 生成组件（Command / Tool / EventListener / KnowledgeEngine / Parser / Page / Webhook） |
| `lbp run` | 针对运行中的 LangBot 运行 / 远程调试插件 |
| `lbp build` | 将插件打包为可分发的 zip |
| `lbp publish` | 发布到 LangBot 插件市场 |
| `lbp login` / `lbp logout` | 登录 / 登出 LangBot 账号 |
| `lbp rt` | 启动独立的插件运行时（控制端口 `5400`，调试端口 `5401`） |
| `lbp box` | 启动独立的 Box 代码沙箱运行时（默认端口 `5410`） |
| `lbp ver` | 打印 CLI / 包版本 |

## 组件类型

插件通过六种组件类型扩展 LangBot，使用 `lbp comp <Type>` 生成：

- **Command** —— 用户触发的指令（如 `!weather tokyo`）
- **Tool** —— 供 AI Agent 调用的 LLM 工具函数
- **EventListener** —— 消息流水线事件的处理器
- **KnowledgeEngine** —— 用于 RAG 的自定义知识库检索
- **Parser** —— 自定义消息 / 内容解析
- **Page** —— 嵌入 LangBot 管理面板的自定义网页

- **Webhook** —— 接收外部系统推送的公开 HTTP URL

## Runner Runtime

SDK 提供 Runner 组件定义、协议实体、运行时分发、运行范围 Host API 辅助函数，以及供需要出站用户侧运行时进程的 Runner/插件包使用的底层守护进程中继原语。
包括 `RunnerAPIProxy` 上运行范围的拉取 API（历史、事件、状态、运行台账），以及 Runner 在 manifest 中声明 `capabilities.steering` 时将后续用户输入吸收到活跃运行中的 `steering_pull`。
SDK 不提供受管理的通用远程 Runner 产品：外部 harness 执行策略、进程启动详情、认证、Workspace 选择及服务商专属行为属于 Runner/插件包、由部署拥有的远程守护进程或受管理 Agent 平台。

Runner 交付保持向后兼容：`steering_pull()` 默认消费输入；`claim=True` 选择租约式交付并要求 `steering_ack()`。
确认与恢复控制调用在 Host 授权约束下可以在源执行截止时间之后完成。`run.cancelled` 为终态结果。

实现检查点恢复的 Runner 声明 `spec.resume: true`。Runtime 通过描述符元数据发布该能力，旧 Host 可忽略它而不拒绝现有能力模式。
Host 重试/恢复返回新的运行 ID，具有新的截止时间及当前资源授权；外部排队运行保留重新排队语义。
恢复在 `ctx.runtime.metadata["recovery"]` 中接收有界源事件；必须恢复已提交工作或失败，而非无声重新开始。
游标隔离最新已提交的源结果，不会回退外部副作用。这是至少一次交付，并非工具恰好一次执行的承诺。

## ExecutionAPI 操作一览与作用域说明

LangBot Core 通过统一的 `ExecutionAPI` facade 暴露 80 项核心业务能力。插件与 Agent Runner 统一经由该 facade 与 SDK 入口访问。

- **通用执行入口**: `api.execution.invoke(operation_id, **arguments)` 与 `api.execution.stream(...)`。
- **Box 沙箱代理扩展**: `LangBotAPIProxy` 现已提供 `@run_scoped` 的 `bind_box`, `import_box_attachments`, `export_box_files`。
- **完整清单与作用域契约**: 详见 [docs/execution_api.md](docs/execution_api.md)。

## 文档

- 插件开发教程 —— https://langbot.app/docs/zh/plugin/dev/tutor
- 调试运行时 / CLI / SDK —— https://langbot.app/docs/zh/develop/plugin-runtime
- 开发环境配置 —— https://langbot.app/docs/zh/develop/dev-config
- ExecutionAPI 操作一览与作用域说明 —— [docs/execution_api.md](docs/execution_api.md)

## 许可证

本包采用 Apache 2.0，但插件运行时（`src/langbot_plugin/runtime/`）单独采用
AGPL。详见 [LICENSE](LICENSE) 与
[运行时 README](src/langbot_plugin/runtime/README.md)。
