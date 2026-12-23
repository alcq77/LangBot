# 发布插件 SDK（`langbot-plugin`）

SDK 与 Core 和官方插件共用 LangBot 仓库，但是有独立版本（`sdk/pyproject.toml` 和
`src/langbot_plugin/version.py`）、独立 CI（`.github/workflows/sdk-*.yml`）和独立 PyPI 软件包。

## 规则

- 通过推送名为 `sdk/vX.Y.Z` 的标签发布（预发布版本：`sdk/vX.Y.ZrcN`）。
  `.github/workflows/sdk-publish.yml` 检查标签与 `sdk/pyproject.toml` 匹配，构建 `sdk/`，
  并将 `langbot-plugin` 发布到 PyPI。如果该版本已存在于 PyPI，不上传任何内容。
- **绝不为 SDK 创建 GitHub Release。** 仓库中的所有 `release: published` 事件均属于 Core：
  Docker `latest`、Core PyPI、发布资源、fnOS、Discord 及变更日志同步均监听该事件，
  LangBot Space 的更新检查也会读取本仓库发布列表。Core 发布工作流仅接受 `v*` 标签，
  但发布列表中的 SDK Release 仍可能让已部署实例看不到 Core 更新。在提升 SDK 版本的 PR 中编写 SDK 发布说明。
- 切勿为 SDK 使用普通 `vX.Y.Z` 标签，那些属于 Core 发布。
- 根目录执行 `uv sync` 会将 Core 精确依赖 `langbot-plugin==X` 解析为可编辑的本地 `sdk/` 源码。
  检出目录、Docker、发布 ZIP 及 fnOS 均携带该源码，可在 SDK 发布前使用协调的 SDK 变更。
- 独立 Core PyPI 软件包保留确切的已发布依赖；其 wheel 不含 SDK 代码。
  发布该软件包前须先发布匹配版本 SDK。独立安装的 Runtime 及插件也需要各自安装兼容 SDK。

## 步骤

1. 提升 `sdk/pyproject.toml` 和 `src/langbot_plugin/version.py` 中的 `version` 并合并
   （`tests/packaging/test_release_metadata.py` 验证两者一致）。
2. 为合并后的提交打标签，并推送：

   ```sh
   git tag sdk/v0.7.25 <commit>
   git push origin sdk/v0.7.25
   ```

3. 确认 **SDK / Publish to PyPI** 运行，以及 https://pypi.org/project/langbot-plugin/. 上的新版本。
4. 对于独立 Core PyPI 软件包，在根目录 `pyproject.toml` 中提升 `langbot-plugin==X`，
   运行 `uv lock`，发布前通过下列门禁。基于源码的 Core 部署无须等待这一发布。

## Core 发布门禁

`scripts/build/check_sdk_release_pin.py` 在独立 Core PyPI 发布工作流内运行。
Docker 及源码分发直接使用检出的 SDK。
PyPI 门禁在以下情况失败：

- Core 固定版本与 `sdk/pyproject.toml` 不一致；
- 该版本不存在于 PyPI；
- 缺少 `sdk/v<pin>` 标签，或该标签之后 `sdk/src` / `sdk/pyproject.toml` 有变更
  （Core 发布提交中包含未发布的 SDK 代码）。

门禁失败时，应先发布 SDK 并提升固定版本，或在发布分支上撤销未发布的 SDK 变更。

## 历史

SDK 是作为 `langbot-app/langbot-plugin-sdk` v0.7.24 快照导入的（`sdk/SOURCE.json`）。
较早的历史、问题、PR 及 `v0.x` 标签仍保存在该归档仓库中。
基线标签 `sdk/v0.7.24` 标记本仓库的导入。
