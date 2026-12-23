# Issue #3438 第一阶段：元数据过滤差分测试原型

第一阶段确认七项发现。后续修复六项，保留两个 pgvector SQL NULL 漂移的严格 xfail。
表格记录原始失败，使每项修复均可追溯至相应反例。

Chroma 将规范合取统一转换一次，用于向量、全文、混合、列表及删除路径。
无匹配条件在调用客户端之前返回。匹配全部的删除操作分批删除 ID，更新全文索引并保留 collection。
Qdrant 对浮点相等使用闭合数值范围，并在成员列表需要浮点比较时对相等条件使用 OR。
Valkey 对空正向成员条件短路，省略空负向成员条件，并为文件 ID 空字符串预留编码令牌。其删除保护仍要求可用谓词。现有空文件 ID 需要重新写入，以填充新索引令牌。

测试集使用独立 Python 真值求值器、真实 Chroma 与 Qdrant 适配器/客户端，以及在 SQLite 上执行的 pgvector SQLAlchemy 谓词。
比较搜索/列表的完整 ID 集及删除后的存活 ID，结果上限超过语料规模。
确定性生成的语料包含缺失字段、数值边界、Unicode、标点以及 Workspace/文件对。
基准求值器按观察到的 Chroma/Qdrant 行为，将缺失字段视为匹配 `$ne`/`$nin`；公开规范契约未明确解决此点。
因此 SQL NULL 差异是语义漂移，并不能证明 SQL 违反了已约定的缺失字段规范。

## 原始反例及处理结果

除非另有说明，`r0` 表示唯一记录。每项失败均在适配器变更前观察到。只有两个 SQL NULL 用例仍为严格 xfail。
以下位置均相对于 `src/langbot/pkg/vector/vdbs/`。

| 发现 | 最小反例 | 基准预期 | 原始结果 | 原产品位置 | 状态 |
| --- | --- | --- | --- | --- | --- |
| Chroma 拒绝顶层 AND | 过滤器 `{"workspace_id":"","file_id":""}`；数据行为 Workspace/文件值 `""` 与 `"!"` 的笛卡尔积，均有 `score=0` | 查询/列表返回唯一 `("", "")` 行；删除只移除该行 | 三条路径均报 `ValueError: Expected where to have exactly one operator` | `chroma.py:161`、`:383`、`:405` | 已修复 |
| Chroma 拒绝同一字段上的多个运算符 | `r0={"file_id":0}`，过滤器 `{"file_id":{"$gte":0,"$lte":0}}` | 查询/列表返回 r0；删除将其移除 | `ValueError: Expected operator expression to have exactly one operator` | `chroma.py:161`、`:383`、`:405` | 已修复 |
| Chroma 拒绝空成员列表 | `r0={"file_id":0}`，过滤器 `{"file_id":{"$in":[]}}` 或 `$nin:[]` | `$in`：无匹配/不删除；`$nin`：匹配/删除 r0 | `ValueError: Expected where operand value to be a non-empty list` | `chroma.py:161`、`:383`、`:405` | 已修复 |
| Chroma 拒绝匹配全量的删除 | `r0={"file_id":"0"}`，过滤器 `{}` | 删除 r0，不留任何行 | `ValueError: Expected where to have exactly one operator, got {}`；删除前 `get` 拒绝它 | `chroma.py:383`、`:385` | 已修复 |
| Qdrant 拒绝浮点相等 | `r0={"score":0.0}`，隐式相等过滤器 `{"score":0.0}` | r0 匹配 | Pydantic `ValidationError`：`MatchValue` 接受 bool/int/string，不接受 float | `qdrant.py:19` | 已修复 |
| SQL NULL 负向谓词语义漂移 | 缺失的 `file_id` 存为 SQL NULL；`{"file_id":{"$ne":"0"}}` 或 `{"file_id":{"$nin":["0"]}}` | 按所述基准 r0 匹配 | SQL 不返回 ID；Chroma/Qdrant 在字段缺失时返回 r0 | `pgvector_db.py:92`、`:104` | 保留 |
| Valkey 丢失空字符串成员语义 | 对 `r0={"file_id":""}`，比较 `$in:[]` 与 `$in:[""]`，以及类似的 `$nin` | `$in`：false 对 true；`$nin`：true 对 false | 两者均编译成 `@file_id:{}`（或 `-@file_id:{}`）。相同查询无法保留两种真值 | `valkey_search.py:322-326` | 已修复 |

Hypothesis 将 Workspace 示例缩减为 `workspace="", file_id="", scores=[0]`，将 Qdrant 浮点相等缩减为 `value=0.0`。
原 Valkey 令牌往返属性缩减至 `values=[], op="$eq"`（标量回退 `""`），未产生可恢复令牌。
永久复现展示空列表与单元素空字符串之间的根本碰撞，不假设服务器解析器行为。
其他行是显式播种的最小复现，而非声称由 Hypothesis 缩减所得。
显式保留最小示例，避免反复缓慢缩减已确认的失败。

## 验证

完整向量单元测试集报告 **216 项通过、0 项失败、2 项 xfail**，耗时 15.12 秒。
独立 Hypothesis 测试集报告 **79 项通过、0 项失败、2 项 xfail**，耗时 14.92 秒。
现有 Chroma 全文与混合集成测试集报告 **5 项通过**，耗时 5.46 秒。Ruff lint 与格式检查通过。

```bash
UV_CACHE_DIR=/tmp/langbot-3438-uv uv run --no-sync pytest tests/unit_tests/vector/ -v
UV_CACHE_DIR=/tmp/langbot-3438-uv uv run --no-sync pytest tests/integration/vector/test_chroma_fulltext_hybrid.py -q
UV_CACHE_DIR=/tmp/langbot-3438-uv uv run --no-sync ruff check src/langbot/pkg/vector/ tests/unit_tests/vector/
UV_CACHE_DIR=/tmp/langbot-3438-uv uv run --no-sync ruff format --check src/langbot/pkg/vector/ tests/unit_tests/vector/test_vdb_filter_hypothesis.py
```

完整单元与 Chroma 集成命令在沙箱中使用临时 `PYTHONPATH=/tmp/langbot-3438-test-env` 运行。
其 `sitecustomize.py` 将选择器等待限制为 5 毫秒，使线程完成可以唤醒事件循环。
未采用它的普通完整单元测试命令在已有管理器测试中停滞。

## 验证范围

- 生成的 Workspace/文件对通过 Chroma 和 Qdrant 搜索、列表及删除检查。
  SQL 隔离检查在 SQLite 上执行谓词之前应用实际 `PgVectorDatabase._scope_conditions`。
- pgvector 保持既有 SQL 负向谓词三值逻辑。
  增加 NULL 匹配将扩大当前过滤删除的合格行。规范契约须先明确缺失字段语义。
- Milvus 检查字面量保留、别名映射、运算符、AND 组合、空集合及不支持字段移除。
  Valkey 检查 TAG 编码往返、数值范围边界及不支持字段移除。此原型均无真实服务器。
  Valkey 对 TAG 索引的 `file_id` 发出数值范围（`valkey_search.py:68`、`:328-334`）；服务器接受情况及语义仍未验证。范围语法检查通过不代表认证。
- SQLite 检查关系谓词，并非 PostgreSQL 向量操作、RLS、语言环境/排序规则或完整 pgvector 适配器会话。
  替代表保留元数据/租户列及主键；向量载荷为无实际作用的 TEXT，省略 PostgreSQL 维度约束。
- SeekDB 单元测试覆盖适配器，没有真实 SeekDB 引擎。不覆盖远程引擎或大规模分页/ANN 行为。
- 仅测试用周期计时器及显式拥有的执行器，使异步线程结果及清理在本沙箱受限套接字唤醒下持续推进。
  不模拟适配器方法、客户端方法或 SQL 执行。
