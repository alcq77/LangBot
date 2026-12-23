# Kafka 持久消息队列部署与运维

本 Fork 默认使用 Kafka，不会在连接失败或主题缺失时自动回退至内存队列。
Kafka 的持久化取代了进程内待执行队列；业务执行状态和路由收据仍保存在 LangBot 数据库中。

## 安装方式

- Docker Compose：`docker/docker-compose.yaml` 随 LangBot 提供独立的 Kafka 4.1.2 单节点和持久卷，启动前自动创建三个主题；Kafka 不发布宿主机端口。
- Kubernetes：`docker/kubernetes.yaml` 包含单副本 StatefulSet、持久卷和集群内服务，应用的 init container 等待 broker 并创建主题。需要可用 StorageClass。该单节点配置不提供高可用；生产多副本集群请采用独立托管的 Kafka，并同步配置应用地址、主题和鉴权。
- 独立源码运行（Windows、Linux、macOS）：先安装并启动官方 Kafka（本项目实际测试使用 4.1.2，需 Java 运行环境）。参考 [Apache Kafka 官方部署文档](https://kafka.apache.org/documentation/)，启用 KRaft 模式、持久化日志目录，并确保 advertised.listeners 是 LangBot 进程可访问的地址。独立本机开发的默认地址为 localhost:9092。

在启动 LangBot 前，用 Kafka 官方工具创建以下主题。下例为本机单节点开发环境，生产环境应根据 Kafka 集群规模设置复制因子及最小同步副本数；不要直接将单节点配置用于高可用场景。

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic langbot.pipeline.v1 --partitions 16 --replication-factor 1
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic langbot.pipeline.v1.admission --partitions 16 --replication-factor 1
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic langbot.pipeline.dlq.v1 --partitions 4 --replication-factor 1
```

完成主题准备后，按正常流程执行 `uv sync --locked` 和 `uv run main.py`。迁移 0080、0081 必须成功，分别创建执行账本与路由收据；迁移 0083 将实例和请求标识字段扩展到 255 字符以兼容已有 `instance_` 和 `debug:` 前缀标识，保留 workspace 标识及 RLS 隔离。备份 Kafka 数据目录以及应用数据库。降级至旧字段长度前，必须检查并导出超长历史收据，迁移会拒绝有损降级。

## 配置

```yaml
pipeline_queue:
    backend: kafka
    bootstrap_servers: localhost:9092
    topic: langbot.pipeline.v1
    admission_topic: null
    dead_letter_topic: langbot.pipeline.dlq.v1
    group_id: langbot.pipeline.v1
    max_inflight: 32
    max_inflight_per_workspace: null
    client_options: {}
```

- `admission_topic: null` 表示执行主题名后追加 `.admission`；三个主题名称必须互不相同。
- `group_id` 用于执行 consumer，admission consumer 使用追加 `.admission` 的组名。不要随意更改组名或执行主题分区数，否则改变 offset 或 key 分区映射可能影响历史顺序。
- 全局并发预算 `max_inflight` 为每条通道独立计算。执行通道的实际容量为此值与 `concurrency.pipeline` 的较小值，admission 通道仍使用原值。每 workspace 默认预算是 `max(1, min(8, 实际容量 // 2))`，也可显式配置 1 至全局上限；若实际执行容量大于 1，执行通道会把显式预算限制为实际容量减一，至少给其他 workspace 留一个执行位置。容量为 1 时无法提供并发公平性。
- 每个分区最多保留一个已取出、未提交且未执行的头部记录；达到 workspace 预算时，该分区暂停，记录没有被丢弃或提交。调度器允许其他未达预算的分区继续执行。不同 workspace 若落在同一物理分区，后续记录仍必须等待头部记录完成。这是保证分区顺序的明确取舍，不是严格跨租户时延保证。
- admission 独立预算与执行通道分离，在同一会话正在执行时仍可路由控制消息；普通消息继续按顺序转发到执行主题。不同实例应使用独立主题与消费组，不能让多个独立数据库共享同一执行主题。
- 可通过 `LANGBOT_KAFKA_BOOTSTRAP_SERVERS`、`LANGBOT_KAFKA_PIPELINE_TOPIC`、`LANGBOT_KAFKA_ADMISSION_TOPIC`、`LANGBOT_KAFKA_DLQ_TOPIC`、`LANGBOT_KAFKA_GROUP_ID` 覆盖对应设置。Kafka 连接参数写入 `client_options`；不要将真实账号密钥提交至仓库。
- 仅为明确的旧部署兼容保留 `LANGBOT_PIPELINE_QUEUE_BACKEND=memory`（无消息持久化），不是 Kafka 故障时的自动降级选项。

## 失败与恢复

执行前可安全重试的失败会有限次重试；确认终态或诊断收据持久保存后，才提交 offset。对已执行但无法判断外部副作用是否成功的记录，标记 UNKNOWN 并进入诊断流程，不能自动重放。Kafka 提供至少一次记录投递，而不是任意外部调用的业务 exactly-once。

DLQ 仅保留来源主题、分区、offset、消息摘要和原因，不保存完整消息正文。排查时同时核对数据库中对应 workspace 的执行、路由状态。发现 UNKNOWN 时需检查业务外部效果，不能盲目重置 offset。

每个逻辑实例由数据库所有者锁保护两条通道：PostgreSQL 使用专用会话 advisory lock，单机持久 SQLite 使用文件锁。连接失效时停止队列，禁止继续执行控制消息；恢复所有权后再重启进程。不要同时启动两个使用同一主题但不同数据库的实例。
