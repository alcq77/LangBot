# JuiceFS Workspace 的稀疏首次使用

在此 Linux 主机的两个测试数据集上，冷 JuiceFS 客户端均约 1.1 秒得到首个正确 LocalAgent 结果。预先主动获取一个压缩归档分别耗时约 2.0 和 5.4 秒，含验证、解压及执行。对于大型 Workspace 的稀疏首次操作，主机侧挂载值得进行部署试验。

| 测试数据 | 普通文件数 | 文件字节 | 打包对象 | 每模式运行数 | 获取并解压归档 | 冷 JuiceFS | 通过冷 JuiceFS 复制整棵目录树 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LocalAgent + 仓库内 SDK 及已安装依赖 | 3,240 | 66,537,398 | 20,929,995 字节 | 4 | 2.031 秒 | 1.062 秒 | 12.171 秒 |
| 相同测试数据加已跟踪的 LangBot 检出版本 | 10,121 | 213,802,077 | 110,061,981 字节 | 2 | 5.363 秒 | 1.141 秒 | 38.023 秒 |

时间为从请求到子进程完成的样本中位数。各模式通过运行 LocalAgent 模型选择及从 Workspace 依赖构造 SDK 消息来产生相同的已校验值。
仅统计挂载时间不包含延迟加载客户端的导入读取。归档基线是从 MinIO 获取的单个压缩快照，通过 SHA-256 验证，并解压至空目录。
通过 FUSE 复制的基线衡量获取每个路径的额外开销。两种主动加载耗时均不衡量 LangBot 的候选检查点实现。

**正确性。** 修改并重命名一个文件、删除另一个文件后，每次 FUSE 试验均卸载，再使用新客户端缓存挂载。
新视图包含预期字节、相对符号链接和空目录，删除结果持久化。额外的真实 SDK nsjail 进程通过挂载的 `/workspace` 读取插件 manifest、写入校验和并退出。
独立挂载读回校验和。隔离进程使用现有隔离设置，不具备 FUSE 设备或 S3 凭据。

**范围。** 基线 `69552f23`、Linux x86-64、Python 3.14.10、JuiceFS CE 1.4.2、单个 SQLite 元数据数据库及绑定回环地址的一次性 MinIO 服务。
所有客户端由同一主机提供对象。每次挂载使用不同客户端缓存；主机、操作系统及 S3 缓存仍为热缓存。
测量的插件任务在隔离 Python 解释器内运行；独立 nsjail 检查验证文件系统访问。
样本覆盖稀疏读取及正常刷新/重新挂载。在开放生产服务商之前，需要单独评估跨主机故障转移、分布式元数据、完整依赖构建、持续写入、多租户、配额计量及中断的写回。

## 复现

使用 Linux 上的一次性文件系统，具备正常工作的非特权 JuiceFS 挂载、Python 3.12+ 与 boto3。
提供已有 MinIO 容器镜像及与探测使用同一 Python 解释器构建的测试数据。
已测试的小型数据集含已跟踪 LocalAgent 包、仓库内 SDK 及其运行时依赖闭包中 56 个已安装发行包；大型数据集还含已跟踪检出版本。
包版本会影响时间及大小。

```sh
fixture=$(mktemp -d)
scratch=$(mktemp -d)
cp -a plugins/Runner/LocalAgent "$fixture/"
uv pip install --python "$VIRTUAL_ENV/bin/python" --target "$fixture/deps" ./sdk
PYTHONPATH=sdk/src python scripts/probes/box_lazy_workspace.py \
  --fixture "$fixture" --work-dir "$scratch" --juicefs "$JUICEFS" \
  --minio-image "$MINIO_IMAGE" --rounds 4 --check-nsjail \
  --cgroup-v1-parent "${LANGBOT_NSJAIL_CGROUP_V1_PARENT:-}" > results.json
```

脚本打印每个样本并创建自己的对象存储容器。在 cgroup v1 主机上使用预授权的 cgroup 父级。
省略 `--check-nsjail` 时仅运行存储比较。

## 冷交接与完整目录树验证

冷恢复作业启动私有 PostgreSQL 元数据服务与 MinIO 对象存储。发布客户端卸载，移除其缓存。
每个读取方从新挂载及新缓存开始。
首个已验证的 LocalAgent 结果之后，探测遍历每个测试数据条目，对每个普通文件计算散列值，并将路径、内容、可执行标记、符号链接目标及空目录与独立计算的源摘要比较。

每次试验记录两个完成时间（`first_result_ms`、`full_result_ms`）。JuiceFS 数据行还在两个边界读取其对象 GET 载荷计数器。
稀疏读取正确性检查要求对象读取非零，且首次使用时获取的字节数小于测试数据逻辑大小。
打包对照组的字节数为下载压缩对象的长度。这些数量排除协议帧、元数据流量及磁盘读取。
共享 Runner 上的时间报告为样本，不设阈值。

**Box cold workspace recovery** 工作流在此探测发生变更时运行。
其 PR 作业使用插件测试数据；计划运行及手动运行包含已跟踪检出版本。两者均使用相同锁定环境组装测试数据。
结果 JSON 及已安装发行包清单作为 Actions 制品上传。本地 Linux 验收还使用可选 nsjail 检查。

```sh
uv sync --dev --frozen
.venv/bin/python scripts/probes/box_workspace_fixture.py "$fixture_path" --with-checkout
PYTHONPATH=sdk/src .venv/bin/python scripts/probes/box_lazy_workspace.py \
  --fixture "$fixture_path" --work-dir "$scratch" --juicefs "$JUICEFS" \
  --minio-image "$MINIO_IMAGE" --postgres-image "$POSTGRES_IMAGE" --rounds 3 > cold.json
```

使用全新测试数据路径、已有临时目录及本地可用容器镜像。
PostgreSQL 将读取方元数据访问与写入方本地文件分开。该配置仍跨客户端共享物理主机、对象存储缓存及操作系统缓存。
完整目录树测量在稀疏读取后进行，并包含产生该结果已花费的时间。
