# SeekDB 向量数据库集成

本文介绍如何将 OceanBase SeekDB 用作 LangBot 知识库功能的向量数据库后端。

## 什么是 SeekDB？

**OceanBase SeekDB** 是一个 AI 原生搜索数据库，在单一引擎内统一关系、向量、文本、JSON 和 GIS，
实现混合搜索及数据库内 AI 工作流。它由 OceanBase 开发，依据 Apache 2.0 许可证发布。

### 主要特性

- **混合搜索**：在单条语句中结合向量搜索、全文搜索和关系查询。
- **多模型支持**：单一引擎支持关系、向量、文本、JSON 和 GIS。
- **轻量**：最低仅需 1 个 CPU 核心和 2 GB 内存。
- **多种部署模式**：支持嵌入式和客户端/服务器模式。
- **兼容 MySQL**：由 OceanBase 引擎驱动，完全符合 ACID 并兼容 MySQL。

## 安装

SeekDB 是 LangBot 的可选功能。标准 LangBot 安装默认使用 Chroma，
不会安装 `pyseekdb` 或其原生绑定。

请选择与 LangBot 运行方式匹配的命令：

```bash
# PyPI / uvx
uvx --from 'langbot[seekdb]@latest' langbot

# Installed package
pip install 'langbot[seekdb]'

# Source checkout
uv sync --extra seekdb
```

## ⚠️ 平台兼容性

### 嵌入式模式

| 平台 | 状态 | 备注 |
|----------|--------|-------|
| Linux x86_64 / ARM64 | ✅ 支持 | 通过 `pylibseekdb` 完整支持嵌入式模式 |
| Apple Silicon 上的 macOS 15+ | ✅ 支持 | 需要 macOS ARM64 的 `pylibseekdb` wheel 包 |
| Apple Silicon 上的 macOS 14 或更早版本 | ❌ 目前不支持 | 发布的原生 wheel 包要求 macOS 15+；关注 [oceanbase/seekdb#1324](https://github.com/oceanbase/seekdb/issues/1324) |
| Intel 上的 macOS | ❌ 目前不支持 | `pyseekdb` 未选择嵌入式绑定 |
| Windows | ❌ 目前不支持 | 未发布 Windows 的 `pylibseekdb` wheel 包 |

**重要**：嵌入式模式要求兼容的 `pylibseekdb` wheel 包。
请勿强制安装或更改为较新 macOS 版本构建的 wheel 包的标签：其中的二进制文件也将 macOS 15 声明为最低部署目标。

### 服务器模式（Docker）

| 平台 | 状态 | 备注 |
|----------|--------|-------|
| Linux | ✅ 支持 | 完整 Docker 支持 |
| macOS | ✅ Docker Desktop 支持 | 此前磁盘慢导致的启动问题已在上游 [oceanbase/seekdb#36](https://github.com/oceanbase/seekdb/issues/36) 中修复 |
| Windows | ⚠️ 取决于容器运行环境 | 使用 Linux 容器并遵循上游镜像文档 |

### 服务器模式（远程连接）

| 平台 | 状态 | 备注 |
|----------|--------|-------|
| Linux | ✅ 支持 | 安装 `seekdb` extra 并连接远程服务器 |
| Apple Silicon 上的 macOS 15+ | ✅ 支持 | 安装 `seekdb` extra 并连接远程服务器 |
| Apple Silicon 上的 macOS 14 或更早版本 | ⚠️ 受上游打包限制 | 即便仅用于服务器模式，`pyseekdb` 目前也需要无法获得的原生 wheel 包；关注 [#1324](https://github.com/oceanbase/seekdb/issues/1324) |
| Intel 上的 macOS / Windows | ✅ 仅支持服务器模式 | 无嵌入式绑定 |

远程服务器模式运行时不使用嵌入式存储。
但能否安装 Python 客户端仍取决于当前平台的 `pyseekdb` 包元数据。

## 配置

### 嵌入式模式（推荐用于开发）

嵌入式模式直接在 LangBot 进程内运行 SeekDB 并在本地存储数据。
此为最简单的设置，无需外部服务。

编辑 `config.yaml`：

```yaml
vdb:
  use: seekdb
  seekdb:
    mode: embedded
    path: './data/seekdb'  # Path to store SeekDB data
    database: 'langbot'    # Database name
```

### 服务器模式（用于生产）

服务器模式连接远程 SeekDB 服务器或 OceanBase 服务器。推荐用于生产部署。

#### SeekDB 服务器

```yaml
vdb:
  use: seekdb
  seekdb:
    mode: server
    host: 'localhost'
    port: 2881
    database: 'langbot'
    user: 'root'
    password: ''  # Can also use SEEKDB_PASSWORD env var
```

#### OceanBase 服务器

如果您使用具有 seekdb 能力的 OceanBase：

```yaml
vdb:
  use: seekdb
  seekdb:
    mode: server
    host: 'localhost'
    port: 2881
    tenant: 'sys'        # OceanBase tenant name
    database: 'langbot'
    user: 'root'
    password: ''
```

## 配置参数

| 参数 | 必填 | 默认值 | 说明 |
|-----------|----------|--------------|-------------|
| `mode` | 否 | `embedded` | 部署模式：`embedded` 或 `server` |
| `path` | 否 | `./data/seekdb` | 嵌入式模式的数据目录 |
| `database` | 否 | `langbot` | 数据库名称 |
| `host` | 否 | `localhost` | 服务器主机（仅服务器模式） |
| `port` | 否 | `2881` | 服务器端口（仅服务器模式） |
| `user` | 否 | `root` | 用户名（仅服务器模式） |
| `password` | 否 | `''` | 密码（仅服务器模式） |
| `tenant` | 否 | None | OceanBase 租户（可选，仅服务器模式） |

## 使用

配置后，LangBot 的所有知识库操作将自动使用 SeekDB：

1. **创建知识库**：向量将存储于 SeekDB 集合中。
2. **添加文档**：将在 SeekDB 中索引文档嵌入。
3. **搜索**：向量相似度搜索将使用 SeekDB 的高效索引。
4. **删除**：移除文档将删除 SeekDB 中的向量。

无需修改代码，只需更新配置！

## 架构细节

### 实现

SeekDB 适配器在 `src/langbot/pkg/vector/vdbs/seekdb.py` 中实现，遵循与 Chroma 和 Qdrant 适配器相同的 `VectorDatabase` 接口。

主要方法：

- `add_embeddings()`：向集合添加带元数据的向量。
- `search()`：进行向量相似度搜索。
- `delete_by_file_id()`：根据文件 ID 元数据删除向量。
- `get_or_create_collection()`：管理集合。
- `delete_collection()`：移除整个集合。

### 向量存储

- 使用 HNSW（分层可导航小世界）索引创建集合。
- 默认距离度量：余弦相似度。
- 默认向量维度：384（根据嵌入自动调整）。
- 元数据与向量共同存储，供过滤使用。

## 相比其他向量数据库的优势

### 对比 ChromaDB
- ✅ 更好的 MySQL 兼容性
- ✅ 混合搜索能力（向量 + 全文 + SQL）
- ✅ 生产级分布式模式支持
- ✅ 轻量嵌入式模式

### 对比 Qdrant
- ✅ SQL 查询支持
- ✅ MySQL 生态集成
- ✅ 更简单的部署（嵌入式模式不需 Docker）
- ✅ 多模型数据支持（不限于向量）

## 故障排查

### 导入错误

如果看到：`SeekDB support is not installed`

解决方案：

```bash
uv sync --extra seekdb
# or: uvx --from 'langbot[seekdb]@latest' langbot
```

### 当前平台无法使用嵌入式模式

**错误**：

```
RuntimeError: Embedded Client is not available because pylibseekdb is not available.
```

**原因**：未为当前操作系统、CPU 架构、Python 版本及 macOS 部署目标安装兼容的 `pylibseekdb` wheel 包。

**解决方案**：改用服务器模式：

1. 在 Linux 服务器或虚拟机上部署 SeekDB。
2. 配置 LangBot 使用服务器模式：

```yaml
vdb:
  use: seekdb
  seekdb:
    mode: server
    host: 'your-seekdb-server-ip'
    port: 2881
    database: 'langbot'
    user: 'root'
    password: ''
```

**替代方案**：使用可在所有平台运行的 ChromaDB 或 Qdrant：

```yaml
vdb:
  use: chroma  # or qdrant
```

### 连接错误（服务器模式）

若 SeekDB 服务器不可达，请检查：

1. 服务器正在运行：`ps aux | grep observer`
2. 端口可访问：`nc -zv localhost 2881`
3. 配置中的凭据正确。
4. 防火墙允许 2881 端口的连接。

### 性能问题

对于大型数据集：

- 使用服务器模式而非嵌入式模式。
- 确保分配充足内存。
- 对于极大规模，考虑 OceanBase 分布式模式。
- 按需调整 HNSW 索引参数。

## 资源

- SeekDB GitHub: https://github.com/oceanbase/seekdb
- pyseekdb SDK: https://github.com/oceanbase/pyseekdb
- OceanBase 文档：https://oceanbase.ai
- LangBot 文档：https://langbot.app/docs

## 许可证

SeekDB 采用 Apache License 2.0 许可证。
