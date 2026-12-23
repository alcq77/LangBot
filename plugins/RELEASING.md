# 独立插件发布

Core 与插件共用源码检出目录，而非发布周期。切勿将插件依赖加入 Core 的 `pyproject.toml`，
不要将插件源码打包到 Core 制品内，也不能使用 Core 发布事件发布插件。

## 开发与测试

从 [catalog.json](catalog.json) 选择一个插件。按照其 README 在自身环境内运行测试。
CI 入口为 `../.github/workflows/` 中五项 `plugins-*-tests` 工作流及目录工作流，
使用独立解释器。LocalAgent 要求 `langbot-plugin>=0.7.18`；
其 CI 使用 `uv sync --extra dev --upgrade-package langbot-plugin` 安装最新稳定 PyPI SDK，
并在执行契约检查及测试之前报告安装版本。其锁文件是依赖解析快照。
`plugins/Runner` 中的本地开发使用仓库内 SDK。
Runner CI 先独立测试固定版本 PyPI SDK，再测试仓库内 SDK。
提高最低 SDK 版本的插件发布前，应先发布所需 SDK。

从仓库根目录执行：

```sh
python plugins/scripts/check_catalog.py
python plugins/scripts/test_repository.py
```

## 仅构建

手动运行 **Plugins / Build package** 工作流，选择相对于目录的路径，例如 `Runner/LocalAgent` 或 `misc/HelloPlugin`。
它只构建该插件并上传未签名的 `.lbpkg` 制品。不创建 GitHub Release，也不联系 Marketplace。
申请发布之前审查选定的修订版及测试结果。

使用独立安装的 SDK CLI，在本地执行的等效流程为：

```sh
cd plugins/misc/HelloPlugin
lbp build
```

仓库根目录及 `plugins/` 根目录都不是插件包。切勿从这两个根目录执行 `lbp build` 或 `lbp publish`。

## 市场发布

现有逐插件 SDK 流程保持不变：

1. 审查该插件的测试、兼容性、发布说明及认证要求。提升该插件的清单版本及适用的项目版本，
   不更改 Core 版本。
2. 保持 `metadata.author`、`metadata.name` 及组件 ID 稳定。
   从根目录执行 `python plugins/scripts/check_catalog.py --write` 更新目录。
3. 在已授权维护者环境中，先使用 `lbp login`，再从选定插件目录运行 `lbp publish`。
   不将凭据置于仓库，也不交给 PR 工作流。
4. 遵循市场草稿/审查流程，在测试工作区验证最终插件版本及从上一版本升级。

合并源码不会改变任何市场提交或现有条目。
移动仓库链接会改变新构建的字节；不能将此前的制品证据当成新归档包的认证。

如还需 GitHub Release 资源，请使用明确的插件命名空间，如 `plugins/HelloPlugin/v0.1.1`，
仅上传该插件软件包。Core 发布工作流拒绝插件前缀发布标签，不得因插件发布而发布 Core。
