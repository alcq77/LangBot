# AGENTS.md

本文件指导代码 Agent 在 LangBot monorepo 的 `sdk/` 中开展插件 SDK 工作（之前为独立的 `langbot-plugin-sdk` 仓库，现已归档）。`CLAUDE.md` 是指向本文件的符号链接。`../AGENTS.md` 中的全仓库规则也适用。

开展非平凡 SDK、CLI、Plugin Runtime、Box Runtime、协议或 SDK + Core 变更前，阅读 `ARCHITECTURE.md`。本文件是工作清单；`ARCHITECTURE.md` 为系统图谱。

## 速览

- 包名称：`langbot-plugin`。
- Python：`>=3.10`。
- CLI 入口：`lbp = langbot_plugin.cli:main`。
- 主要使用方：LangBot 主仓库及第三方插件。
- 运行时许可证：`src/langbot_plugin/runtime/` 为 AGPL；其余为 Apache 2.0。
- LangBot Core 精确声明该包（`../pyproject.toml` 中的 `langbot-plugin==X`）；根目录 `uv sync` 将其解析为可编辑的 `sdk/`。独立 Core PyPI 安装仍保留已发布依赖。
- 发布：`sdk/vX.Y.Z` 标签发布至 PyPI；绝不发布 GitHub Release。参见 `RELEASING.md`。

## 常用命令

```bash
uv sync --dev
uv run lbp --help
uv run lbp ver
uv run lbp init MyPlugin
uv run lbp comp Command
uv run lbp run
uv run lbp build
uv run lbp publish
uv run lbp rt
uv run lbp box
```

针对性验证：

```bash
uv run pytest tests/api -q
uv run pytest tests/cli -q
uv run pytest tests/runtime -q
uv run pytest tests/box -q
uv run pytest tests/packaging/test_installed_cli_blackbox.py -q
uv run python scripts/check_action_consistency.py
```

## 查阅位置

- 架构图谱：`ARCHITECTURE.md`。
- CLI 入口及选项：`src/langbot_plugin/cli/__init__.py`。
- 插件 SDK API：`src/langbot_plugin/api/`。
- Plugin Runtime：`src/langbot_plugin/runtime/`。
- Box Runtime：`src/langbot_plugin/box/`。
- 操作协议：`src/langbot_plugin/entities/io/` 及 `src/langbot_plugin/runtime/io/handler.py`。
- 插件教程： https://langbot.app/docs/zh/plugin/dev/tutor.
- Runtime/CLI/SDK 调试： https://langbot.app/docs/zh/develop/plugin-runtime.
- LangBot Core：仓库根目录（`../`），Core 代码在 `../src/langbot/`。

## 与 LangBot Core 联合测试

除非另有说明，本文件所有命令均从 `sdk/` 目录运行。修改共享实体、组件契约、操作载荷、Plugin Runtime 或 Box Runtime 时，在同一 PR 中修改 Core 桥接并测试双方：

```bash
# from the repository root: install Core and this checkout's SDK
uv sync --dev
uv run main.py
```

所有 Core CI 作业均使用该本地源码。`Core with in-tree SDK` 作业（`.github/workflows/run-tests.yml`）也执行跨组件契约测试；SDK 自身测试集在 `sdk-tests.yml` 中运行。独立插件检查保留与已发布 SDK 兼容的路径。

独立运行时流程：

```bash
# Plugin Runtime, default control :5400 and debug :5401
uv run --no-sync lbp rt

# Box Runtime, default :5410
uv run --no-sync lbp box
```

然后按需配置 LangBot：

- 插件运行时：`plugin.runtime_ws_url: ws://localhost:5400/control/ws`，使用 `--standalone-runtime` 启动 LangBot。
- Box 运行时：`box.runtime.endpoint: ws://127.0.0.1:5410`，选择 `box.backend`，使用 `--standalone-box` 启动 LangBot。

## 变更规则

- 将操作枚举及 Pydantic 模型视为跨进程 API 契约；同步更新调用方、处理器与测试。
- 不要在枚举定义之外重复操作字符串。
- 组件契约变化时，保持生成的插件模板、组件基类、CLI 渲染行为及文档一致。
- 根目录 `uv sync` 及 `uv run` 使用本检出版本的 SDK。将已发布 SDK 的兼容性检查保留在隔离环境内。
- 注释及 docstring 保持英文，面向用户的标签/说明应支持国际化。
- 提交消息格式：`<type>(<scope>): <subject>`。

## 运行时常见问题

- 直接在本地运行 LangBot 通常通过 stdio 启动 Plugin Runtime；stdio 断开无法自动重连。
- 占用 `5400`/`5401` 的孤立 Runtime 进程经常破坏 `lbp run` 调试。
- Docker 部署使用 `langbot_plugin_runtime:5400/control/ws` 和 `langbot_box:5410` 作为服务主机。
- Box 误报“no backend”通常表示缺少 Docker 套接字权限，而不是 Docker 不可用。
- 容器内 nsjail 需要主机 cgroup 命名空间才能使用 cgroup v2 限制；不要用 `RLIMIT_AS` 伪造内存限制，否则会破坏预留大规模虚拟内存的工具。
- 不支持 `python -m langbot_plugin.box` 入口；请使用 `lbp box`。
- `CLAUDE.md` 是指向本文件的符号链接；编辑 `AGENTS.md`，而非符号链接。

## 原则

- 保持简单直接。
- 不要无必要地增加实体。
- 八荣八耻

    以瞎猜接口为耻，以认真查询为荣。
    以模糊执行为耻，以寻求确认为荣。
    以臆想业务为耻，以人类确认为荣。
    以创造接口为耻，以复用现有为荣。
    以跳过验证为耻，以主动测试为荣。
    以破坏架构为耻，以遵循规范为荣。
    以假装理解为耻，以诚实无知为荣。
    以盲目修改为耻，以谨慎重构为荣。
