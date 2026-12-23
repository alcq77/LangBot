# 预置依赖契约

`.github/workflows/optional-contracts.yml` 针对可选产品依赖运行三个隔离作业。
每个作业预置其依赖，并拒绝缺失、跳过、失败或错误的必需用例。
这些是真实集成边界的测试；移除它们或以虚构外部实现替代会丧失覆盖范围。不需要生产凭据或外部模型账户。

测试数据有意固定版本以保证可复现性，不代表每个外部仓库的最新版本均通过。
仅在重跑相关契约后更新固定版本。该工作流与 PR #2632 中解析最新版 LocalAgent Space 的工作相互独立。

## 官方插件标识边界

`tests/fixtures/legacy_plugin_identity_sources.json` 中的源码锁记录了官方仓库内源码根目录及所使用 Python 源文件的 SHA-256。
CI 使用同一 Core 检出版本中的 `plugins/`，无需第二份插件检出。
测试在执行真实标识方法、其实际配置错误类及真实 `scoped_identity` 依赖之前验证文件摘要。不构建服务商 HTTP 客户端。

原始测试预期裸上游用户 ID，且仅从硬编码的相邻检出版本提取一个方法。
当前受支持插件有意按 Workspace 或可信安装为 ID 设置命名空间，因此仅预置旧测试会产生虚假失败。当前测试数据为：

- 官方仓库：`langbot-app/LangBot`，源码根目录 `plugins/`
- 修订版：`in-tree`；检出修订版同时选择 Core 及插件
- 插件版本索引于 `plugins/catalog.json`
- 全部高于 Core 当前迁移最低版本（0.1.10；TboxAgent 0.1.8）

19 个 Host 来源/恢复测试保留原有准确的原始标识断言。
使用方边界在此前八个用例基础上增加专用/共享配置档：
16 个真实插件用例验证独立规定的会话/事件/机器人来源、当前文档化的命名空间，以及拒绝缺失可信标识的情况。
共享用例使用真实 SDK `bind_invocation` 及 `InstallationBinding`。它们并非完整插件安装、服务商 API 或迁移准入测试。

已文档化的语义变化记录于每个固定版本插件的 `SHARED_RUNTIME.md`，例如 [Dify 上游标识迁移](https://github.com/langbot-app/langbot-plugins/blob/7ad54b1a139d88113bc55128326800ed29779737/Runner/dify-agent/SHARED_RUNTIME.md#upstream-identity-migration)。
较旧的裸 ID 源码修订版也通过旧测试，但其 manifest 版本低于 Core 迁移最低版本。因此有意不使用它来声称当前兼容性。

使用固定修订版的官方检出版本运行：

```bash
export LANGBOT_LEGACY_PLUGIN_ROOT="$PWD/plugins"
uv run --frozen pytest --required-suite plugin_identity -q -rs
```

变量未设置时允许显式跳过本地先决条件。空变量、缺失文件、逃逸测试数据根目录的路径或散列值不匹配均失败。
CI 选择 `plugin_identity` 测试集，要求每个选中用例通过且无跳过。

## 嵌入式 SeekDB

作业使用已提交至 `uv.lock` 的版本与 wheel 散列，通过 `uv sync --dev --extra seekdb --frozen` 进行安装：pyseekdb 1.4.0.post1 及 pylibseekdb 1.4.0。
针对真实嵌入式引擎运行现有两个慢速测试，覆盖 upsert/文本保留及全文/混合相关性排序。
测试提供自身小型嵌入向量，无须下载模型。

```bash
uv sync --dev --extra seekdb --frozen
uv run --no-sync pytest --required-suite seekdb \
  -q -rs --durations=5 --junitxml=seekdb-contract-results.xml
```

此隔离 Linux 作业保持原生依赖启动故障可见，而非视作跳过。可用时上传 JUnit 结果及原生启动日志。
可选包缺失或原生引擎故障不计为契约通过。

## 编译后的 CLI HTTP 契约

`Compiled CLI HTTP Contract` CI 作业使用真实 `lbctl` 进程，针对绑定回环的 Core HTTP 服务运行，使用临时 SQLite 数据及合成运行时服务商。
检查命令解析、API 密钥/Workspace 及能力发现、知识引擎/解析器路由、沙箱诊断、流水线扩展更新、流水线执行及监控读取。
不需要生产账户、外部模型服务、Docker 或运行中的 LangBot 部署。

CI 使用 Go 1.26.8 构建官方 [`langbot-app/langbot-cli` v0.2.0 源码](https://github.com/langbot-app/langbot-cli/tree/3bd20eecd4771b1fe5d0dca61d8b5523182e7bd9)，固定至提交 `3bd20eecd4771b1fe5d0dca61d8b5523182e7bd9`。
模块版本及校验和来自该检出版本的 `go.mod` 与 `go.sum`。
作业验证模块，并通过 `CGO_ENABLED=0`、`-mod=readonly` 及 `-trimpath` 构建。
它要求 CLI HTTP 行为契约，并拒绝跳过。

使用固定的官方 CLI 检出版本与 Go 1.26.8 在本地运行：

```bash
# In the official langbot-cli checkout:
git checkout 3bd20eecd4771b1fe5d0dca61d8b5523182e7bd9
export GOTOOLCHAIN=local CGO_ENABLED=0
go mod download
go mod verify
go build -mod=readonly -trimpath -o ./bin/lbctl ./cmd/lbctl
export LANGBOT_CLI_BIN="$(pwd)/bin/lbctl"

# In the LangBot Core checkout:
uv run --frozen pytest --required-suite compiled_cli -q --tb=short -rs
```

没有 `LANGBOT_CLI_BIN` 时，此测试仍为显式本地跳过。
设置后，必须指向真实可执行的编译产物。
CI 提供绝对路径，将二进制缺失、命令失败或用例跳过视为失败。
接受新 CLI 版本前谨慎更新源码固定版本，并重跑契约。

## 必需测试集策略

CI 预置依赖并调用 `pytest --required-suite SUITE`。
已注册测试集为 `postgres`、`local_agent`、`security`、`compiled_cli`、
`plugin_identity` 及 `seekdb`。
测试携带显式测试集标记；混合 SQLite/PostgreSQL 的 fixture 只标记其 PostgreSQL 参数。
新标记用例自动发现，无须编辑工作流文件列表或数量。

`tests/utils/required_suites.py` 列出每个测试集的稳定行为义务。`@pytest.mark.contract('name')` 标识用例所验证的行为。
只有新增或废弃行为义务才会改变该策略；重命名、移动或参数化现有测试不会改变策略。
必需测试集不运行未标记的同类测试。

若缺失行为义务、没有选择用例，或任何选中用例失败、错误、跳过或 xfail（包括 fixture 设置/拆除），则必需执行失败。
拒绝部分 `-k`、`-m` 及 `--deselect` 过滤。
`--collect-only` 验证选择，不声称执行。
没有 `--required-suite` 时，可选本地先决条件仍可照常跳过。
JUnit 仍为制品，而非预期测试清单的第二来源。

这些检查防止遗漏执行；无法证明行为标记真实或断言能够发现缺陷。仍须通过审核及变异检查确立断言质量。
