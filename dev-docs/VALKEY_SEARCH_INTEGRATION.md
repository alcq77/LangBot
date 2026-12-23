# Valkey Search 向量数据库集成

本文档描述如何使用 **Valkey Search**（`valkey/valkey-bundle` 内置的搜索/向量模块），作为 LangBot 知识库（RAG）功能的向量数据库后端。

## 什么是 Valkey Search？

**Valkey Search** 为 [Valkey](https://valkey.io/) 增加向量相似度搜索与全文搜索。
Valkey 是从 Redis OSS 分叉的 BSD 许可证开源内存数据存储。
该模块在 `valkey/valkey-bundle` 镜像中与其他模块（JSON、Bloom、LDAP）一同分发。

LangBot 通过官方 [`valkey-glide`](https://pypi.org/project/valkey-glide/)
客户端（Rust 核心 + 异步 Python 包装器）与 Valkey 通信，使用其原生 `ft`（搜索）命令命名空间。

### 关键功能

- **向量搜索**：通过 HNSW 进行 ANN 近似搜索，或通过 FLAT 精确搜索，使用 COSINE / L2 / IP 距离度量
- **全文搜索**：在索引文本字段上匹配词项、前缀及短语
- **混合搜索**：元数据/文本过滤先选择候选，再由 KNN 排序
- **内存速度**：向量与文档存为 Valkey HASH 键
- **认证 + TLS**：面向生产（toB / SaaS）部署提供可选用户名/密码及 TLS

### 许可证

- Valkey 核心与 Search 模块为 **BSD-3-Clause**。
- `valkey-glide` 客户端为 **Apache-2.0**。

两者均与 LangBot 兼容。

## 安装

Linux 及 macOS 自动包含 Valkey Search 支持。官方 `valkey-glide` 客户端当前不发布 Windows 包，因此 LangBot 在 Windows 上跳过此可选依赖。LangBot 在该平台仍可使用，但 Valkey Search 后端不可用。
在受支持平台手动安装客户端：

```bash
pip install 'valkey-glide>=2.5.2,<3.0.0'
```

另需一个运行中且已加载 Search 模块的 Valkey 服务器。最简单的方式是使用捆绑镜像：

```bash
# Run valkey-bundle (includes the Search module) on host port 6380
podman run -d --name valkey-test-langbot -p 6380:6379 valkey/valkey-bundle:9.1.0
# (docker run ... works identically)
```

`valkey-bundle` 提供多架构镜像（linux/amd64 + linux/arm64），因此 CI（x86_64）及 Apple Silicon 开发机均可运行。

## 配置

Valkey Search **需要显式选择加入，默认禁用**。默认 `vdb.use` 保持 `chroma`，已有单进程部署不受影响。
启用时编辑 `config.yaml`：

```yaml
vdb:
  use: valkey_search
  valkey_search:
    host: 'localhost'
    port: 6379            # use 6380 if you started the container as shown above
    db: 0
    password: ''          # optional (ACL / requirepass) — never logged
    username: ''          # optional (ACL user)
    tls: false            # optional (toB / SaaS)
    index_algorithm: 'HNSW'   # HNSW | FLAT
    distance_metric: 'COSINE' # COSINE | L2 | IP
    request_timeout: 5000     # per-request timeout in ms
```

| 选项 | 默认值 | 说明 |
|--------|---------|-------------|
| `host` | `localhost` | Valkey 主机 |
| `port` | `6379` | Valkey 端口 |
| `db` | `0` | 逻辑数据库 ID |
| `password` | `''` | 可选认证密码（空 = 无认证）。绝不记录日志。 |
| `username` | `''` | 可选 ACL 用户名。配置用户名但没有密码时按失败即关闭处理（抛出异常），而非无认证连接。 |
| `tls` | `false` | 为连接启用 TLS |
| `index_algorithm` | `HNSW` | `HNSW`（近似）或 `FLAT`（精确） |
| `distance_metric` | `COSINE` | `COSINE`、`L2` 或 `IP` |
| `request_timeout` | `5000` | 每请求超时，单位毫秒。valkey-glide 默认值（250 毫秒）在负载下执行向量 KNN 时过低；远程/跨可用区 Valkey 可进一步提高。 |

### 连接行为

后端使用**惰性**连接（`lazy_connect=True`）：首次使用时创建客户端，连接延迟至第一个命令。
因此 Valkey 服务器配置不正确或不可达**不会**阻止 LangBot 启动，知识库操作会在调用时出错；可将 `vdb.use` 切回其他后端恢复。

连接将固定 `client_name` 设为 `langbot_vector_client`，以便在 `CLIENT LIST` 及监控仪表盘中识别。

## 支持的搜索类型

| 类型 | 行为 |
|------|----------|
| `vector` | 对嵌入字段进行纯 KNN |
| `full_text` | 对索引的 `document` 文本字段进行词项/短语匹配 |
| `hybrid` | 元数据/文本过滤**预选**候选，再由 KNN 对其排序 |

### ⚠️ 重要：不遵循 `vector_weight`

Valkey Search 混合查询采用**先过滤再 KNN** 模型：过滤（及/或全文子句）缩小候选集，KNN 阶段再按向量距离为剩余候选排序。
**不具备原生加权分数融合**（与 SeekDB 的 RRF boost 等不同）。

为保证接口兼容性，后端仍接受 `vector_weight` 参数，但**忽略**它。传入不同权重不改变结果排序。
首次提供非默认权重时，后端记录一次警告。

若未来需要加权混合排序，可在**应用侧**添加（分别进行向量 KNN 及全文搜索，再融合分数）。本次集成刻意不包含该范围。

## 元数据与过滤

文档作为 Valkey HASH 键存储于前缀 `kb:{collection}:{id}` 下，包含：

- `vector`：嵌入，以小端 FLOAT32 打包
- `document`：原始文本（索引为 TEXT 以支持全文/混合搜索）
- `file_id`：提升为索引 TAG 字段，使其可过滤
- `metadata_json`：完整元数据 dict，按 JSON 原样保留

只有**已索引**字段可过滤，当前为 `file_id`。
引用未索引元数据键的过滤器被丢弃，并记录警告（与 Milvus 及 pgvector 后端采用相同务实做法）。
所有其他元数据仍经 `metadata_json` 完整往返。

支持的过滤运算符（规范 Chroma 风格 `where` 语法）：`$eq`、`$ne`、`$gt`、
`$gte`、`$lt`、`$lte`、`$in`、`$nin`。多个顶层键以 AND 连接。

## 测试

单元测试（过滤映射、float32 打包、回复解析、导入守卫）在快速通道运行，无须服务器：

```bash
uv run pytest tests/unit_tests/vector/test_valkey_search_filter.py -q
```

集成测试为受 `TEST_VALKEY_URL` 控制的**慢速门禁**，需要运行中的服务器：

```bash
podman run -d --name valkey-test-langbot -p 6380:6379 valkey/valkey-bundle:9.1.0
TEST_VALKEY_URL=valkey://localhost:6380 \
    uv run pytest tests/integration/vector/test_valkey_search.py -m slow -q
```

上游默认快速 CI 通道（`-m "not slow"`）跳过这些测试，与现有 PostgreSQL 迁移测试的先例一致。

## 故障排查

| 症状 | 原因 / 修复 |
|---------|-------------|
| 测试以“Valkey Search module not available”跳过 | 服务器为不含 Search 模块的普通 Valkey。使用 `valkey/valkey-bundle` 镜像。 |
| 调用时发生 `ConnectionError` | 检查 `host`/`port`/认证；注意 `lazy_connect` 会将错误延迟至首次使用。 |
| 插入后立即搜索无结果 | Search 索引器异步工作，结果短暂延迟后可见。集成测试通过轮询/重试适应此行为。 |
| 混合排序忽略 `vector_weight` | 预期行为，参见上文注意事项。 |

## 生产考虑事项

- **集群模式**：集群模式中的 Valkey Search 使用额外协调端口。本集成面向独立模式，集群支持为未来考虑事项。
- **持久化**：若知识库须在重启后保留，配置 Valkey RDB/AOF 持久化；否则内存存储是临时的。
- **安全**：任何非本地部署应设置 `password`/`username` 及 `tls: true`。凭据绝不写入日志。
