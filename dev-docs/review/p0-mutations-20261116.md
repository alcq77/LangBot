# P0 变异实验，2026-11-16

选中的快速测试遗漏了两个可重复的输入边界：恰好达到允许值的内容大小，以及字符串权限值。它们也未直接调用 `installation_context`。
新增测试使用真实已持久化的 SQLite 数据行，拒绝安装标识改变、过期修订版/摘要、已禁用安装、丢失授权及执行上下文改变。

这是针对三个函数的有界实验，不是仓库变异分数或测试捕获生产缺陷数量的估算。产品代码未更改。
每个变异体的差异、退出码、存活处理及代表性确认结果记录于[结果数据](p0-mutations-20261116.json)。

## 结果

产品基线：`fef053f7f55e1776fd31d6c26ae2f63e96dba4d9`；捆绑 SDK
`langbot-plugin 0.7.25`；Linux/Python 3.12；`mutmut 3.8.1`。
全部执行使用开发检出版本外的独立 Linux 副本。生成器在三个源码模块中产生 1,533 个变体；三个函数模式选择了 102 个不同变体。其余 1,431 个不在本实验范围。

| 选定函数 | 初始已杀死 / 存活 / 未覆盖 | 补充后，两轮运行各自结果 |
| --- | --- | --- |
| `ContentStore._validated_value`（20） | 12 / 8 / 0 | 13 已杀死，7 存活 |
| `require_permission`（9） | 7 / 2 / 0 | 8 已杀死，1 存活 |
| `installation_context`（73） | 0 / 0 / 73 | 66 已杀死，7 存活 |
| 合计 | 19 / 10 / 73 | 87 已杀死，15 存活 |

未修改代码的基线在补充前通过 58 项测试，补充后通过 64 项。两次全新 mutmut 执行的最终 102 个结果完全一致。
任何编译/导入/基础设施错误、超时或未覆盖变体均不计为杀死。
初始 73 个未覆盖变体描述的是选定快速测试文件；现有完整进程权限测试集在子进程中调用该函数，本次 mutmut 运行未追踪它。

另有三个具有代表性的引擎生成变更，分别应用于另一个隔离副本，并各自在独立 pytest 进程中检查两次：

- 内容大小边界从 `>` 改为 `>=`：原始版本通过；变异体每轮在恰好达到上限的断言处失败一次。
- 强制将传输格式的权限字符串转换为枚举：原始版本通过；变异体每轮在字符串权限测试处失败一次。
- 将过期修订版/摘要的析取改为合取：原始版本通过；变异体每轮在两个独立的过期绑定用例中均失败。

这些是行为故障，而非编译失败。其余杀死结果包含已有测试断言的诊断信息变化；87 个杀死不代表 87 个不同业务缺陷。

## 剩余 15 个变体

对当前调用链，全部 15 个分类为 `NO_NEW_TEST_JUSTIFIED`；这不是针对未来调用方或配置变更的等价性证明。

| 函数及 mutmut 后缀 | 未新增测试的原因 |
| --- | --- |
| `_validated_value`：5、6、7、8 | 修改大小错误文本。读取调用方在进入该辅助函数前已强制检查上限；缓存 Skill 发布路径使用其发布上限。 |
| `_validated_value`：18、19 | 修改摘要错误前缀/大小写，同时保留失败行为。精确英文措辞不是契约。 |
| `installation_context`：15、16、17、27、28、29 | 修改禁用/过期诊断前缀或大小写。测试强制检查拒绝、错误码及非空字符串消息。 |
| `_validated_value`：4 | 将辅助函数上限替换为默认值。公开读取已经检查请求的上限；未通过当前调用方证明存在有效输入反例。调用方变化时重新评估。 |
| `require_permission`：2 | 对 `Permission`（一个 `StrEnum`）进入字符串分支；下游检查再次进行归一化。枚举与传输字符串的授权行为保持一致。 |
| `installation_context`：31 | 使用默认操作目录。兜底构建相同的当前静态 `ApplicationAPI` 目录。生产目录变为可配置时重新评估。 |

## 复现有界运行

使用一次性 Linux 副本和 `uv sync --dev --frozen`。
仅在该一次性环境中使用 `uv pip install mutmut==3.8.1` 安装引擎；这不是新应用依赖。
将下述配置追加到该副本的 `pyproject.toml` 中：

```toml
[tool.mutmut]
source_paths = ["src/"]
only_mutate = [
  "src/langbot/pkg/api/authz.py",
  "src/langbot/pkg/api/application/plugin_permissions.py",
  "src/langbot/pkg/storage/content.py",
]
pytest_add_cli_args_test_selection = [
  "tests/unit_tests/api/http/test_authz.py",
  "tests/unit_tests/api/test_plugin_permissions.py",
  "tests/unit_tests/api/test_installation_authority.py",
  "tests/unit_tests/storage/test_content_store.py",
]
pytest_add_cli_args = ["-q", "--tb=short"]
also_copy = ["pytest.ini", "sdk/", "res/"]
timeout_multiplier = 3.0
timeout_constant = 5.0
use_git_change_detection = false
```

```sh
uv run --no-sync pytest tests/unit_tests/api/http/test_authz.py \
  tests/unit_tests/api/test_plugin_permissions.py \
  tests/unit_tests/api/test_installation_authority.py \
  tests/unit_tests/storage/test_content_store.py -q
uv run --no-sync mutmut run '*require_permission*' '*installation_context*' \
  '*_validated_value*' --max-children 4
uv run --no-sync mutmut results --all true
```

初始结果使用基线源码/测试，并省略新的权限测试文件。重复运行必须清除选定退出码缓存或使用全新副本；读取缓存结果不等于再次执行。
评估新变更时，保留原始代码基线、每变异体结果及 pytest 失败记录。

P0 进程/镜像验收独立于本次快速变异实验。
真实模型行为、非宿主 Box 后端、崩溃注入及全部历史升级版本均不属于该变更已证明的覆盖范围。
