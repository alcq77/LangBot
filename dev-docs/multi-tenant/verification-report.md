# Cloud v2 多租户验证报告

日期：2026-07-24

状态：`FOUNDATION AND CONTROL PLANE VERIFIED — PRODUCTION ACTIVATION REMAINS GATED`（基础及控制平面已验证，生产激活仍受验收关卡限制）

本报告记录一个逻辑 LangBot 实例服务多个 Workspace 租户的实现及验证证据。
涵盖开源 Core、共享 Plugin/Box Runtime、闭源 Space 适配器，
以及 Space Cloud v2 模块化单体控制平面。
它不声称生产 Cloud 部署现已可以启用 `CLOUD_V2_ENABLED`。

## 仓库引用及范围

- LangBot Core：分支 `feat/multi-tenants`，提交 `e8a09b7537ef285a967f24add05fdb9bb557b97e`
- langbot-plugin-sdk：分支 `feat/multi-tenants`，head `ca545d079ca1657a5d4efb4e31bfeafe1a374a46`
- langbot-space：分支 `feat/cloud-v2-control-plane`，head `ce41ff370e94a405f70e2fbb2f99b0946e0e0387`
- 闭源 Core 适配器：`langbot-space/cloud-adapter`
- SDK 协议/软件包版本：`0.4.18`

Core 固定 SDK 提交 `e7d946af4a6b1494fbe74627c1815ace19ac8991`；
SDK 分支 head 增加仅 CI 的后续变更。
Cloud v2 是全新的多 Workspace 部署，不为每个租户配备独立 Pod、数据库、队列或 Runtime。
旧版 Space Pod 仅保留为兼容接口。

## 已实现的产品及安全边界

### Workspace 与身份

- SaaS 有一个稳定的 `instance_uuid`；`workspace_uuid` 是租户键。
- 注册 Account 在同一 PostgreSQL 事务内创建其个人 Workspace 及所有者 Membership。
- 一个 Workspace 可包含多个用户，拥有 owner、admin 和 member 角色。
  接受邀请基于令牌哈希、绑定邮件、单次使用、并发安全，并在加锁期间检查成员上限。
- 社区版仍恰好有一个本地 Workspace，同时支持多个 Account 和固定 RBAC 角色。
  必须安装闭源适配器才可注入 SaaS 策略；单独配置无法启用它。
- 禁用或删除的 Account 无法使用密码/验证码/OAuth 登录、会话、刷新/访问令牌或个人访问令牌。

### 闭源 Space 控制平面

- `CLOUD_V2_ENABLED` 默认为 false。无效或不完整配置导致启动失败，禁用端点返回 503。
- Space 持有 Workspace/Membership/Invitation、版本化套餐、订阅、权益、用量事件、目录 outbox 及签名实例 Manifest。
- Free 和 Pro 是 Workspace 套餐。Pro 投影一个托管全局沙箱；Free 不投影任何沙箱。
  首个版本中两者均强制关闭 stdio MCP。
- 订阅变更使用 Workspace advisory 锁、预期权益修订、单个有效订单唯一性、
  幂等用量摄入、周期末降级、续订及惰性到期结算。
- 向 New API 配置账户及投影配额使用 PostgreSQL 事务 outbox、副本安全领取、
  重试/退避、修订隔离，以及数据库强制执行的身份/用户/令牌所有权。不引入额外服务。
- EPay 与 Stripe 回调绑定已锁定订单的 Provider 标识、金额、币种、渠道/会话、过期时间及 Provider 交易 ID。
  重放幂等，EPay 仅支持 CNY，通过逐订单加密快照支持凭据轮换，
  永久履约冲突保留供对账。
- 目录快照及逐 Workspace 增量读取使用带最高水位游标的可重复读、只读事务。
  Core 存储副本局部消费者游标、共享 PostgreSQL 投影状态、快照覆盖范围及 inbox 行。
- `/cloud` 页面选择 Workspace，显示其独立订阅、权益、限额和用量。
  Cloud v2 禁用或后端未暴露功能字段时，使用完整旧版 Welcome/Pod UI。

### PostgreSQL 和 pgvector

- SaaS 业务数据使用单个 PostgreSQL 共享模式，应用作用域加强制 RLS。
  Cloud 目录写入与本地租户写入分离。
- 投影 Account 和 Membership 修订单调递增。
  墓碑移除成员身份，过时修订无法使其复活。
- pgvector 与业务 PostgreSQL 数据库共用，仍限定 Workspace 作用域。
- Space 在应用种子数据前运行版本化 SQL 迁移。
  全新数据库、部分迁移前数据库及已有基线路径均收敛，不需要启动时 `AutoMigrate`。

### 共享 Plugin Runtime

- 单个实例作用域的可信 Supervisor 服务多个 Workspace。
- 每个启用安装有自己的 nsjail 进程，绑定至
  `(instance, workspace, execution generation, installation, runtime revision,
  artifact digest)`。
- 已验证的相同摘要代码及依赖文件只读挂载并可共享；
  home、tmp、data、进程命名空间、注册能力及 cgroup 均为私有。
- 实例配置持有 CPU、内存、PID、打开文件及文件大小限制。插件 Manifest 不能增加这些限制。
- 内存包含 swap：nsjail 接收 `memory.max` 和 `swap.max=0`。
- 意外 worker 退出通过完成回调恢复，使用有界逐安装指数退避。
  移除、对账、Runtime 关闭以及容器 SIGTERM 执行从优雅终止到 SIGKILL 的有界回收。

### 共享 Box Runtime 和 MCP

- 单个共享 Box 控制平面服务绑定 Workspace 的逻辑会话。
- Cloud 授权在首个版本中为拥有权益的 Workspace 允许最多一个持久 `global` 会话，
  不允许托管进程。
- Cloud 固定为 nsjail 和关闭网络。Core 和 Box 通过已认证标记挑战证明共享持久 Workspace 挂载。
- stdio MCP 独立受限，并在 Cloud v2 强制关闭。
- 当前 nsjail Box 后端不提供硬字节/inode 配额，
  故 Cloud 就绪检查正确拒绝启动，而非无声使用软目录扫描。

## 自动化验证

### LangBot Core

```text
uv run --no-sync pytest -q
  2590 passed, 32 skipped, 177 warnings

real PostgreSQL migration, pgvector, and release-migrator suites
  21 passed, 11 warnings

uv run --no-sync ruff check .
uv lock --check
git diff --check
  passed
```

完整套件在未安装闭源适配器的情况下运行，证明开源单 Workspace/多用户路径保持独立可用。
安装适配器后，针对性的闭源适配器、目录投影、Runtime 连接器、Box 清理及配置套件也通过。

### Plugin SDK 和真实 Linux Runtime

```text
SDK full suite
  1226 passed, 22 existing warnings

Ruff check and format check
git diff --check
  passed
```

使用主机 cgroup 命名空间的特权 Linux 测试容器运行一个共享 Runtime 和两个 Workspace 安装：

- 两个 worker 引用相同制品 inode；
- home、tmp 和 data inode 不同；
- 每个插件在其私有 PID 命名空间仅看到 PID 1；
- 被篡改的绑定及未知安装被拒绝；
- worker 环境中无控制令牌；
- cgroup 不同，具有 `memory.max=134217728`、`memory.swap.max=0`、
  `pids.max=32` 和 `cpu.max=500000 1000000`；
- 访问 256 MiB 内存后以退出码 137 退出且 swap 无增长；
- 第 32 次 fork 以 `EAGAIN` 失败；
- 对账及容器 SIGTERM 移除 worker cgroup。

同一次运行从非根工作目录启动 Runtime，覆盖 nsjail 绝对挂载源规范化。

### Space 后端、适配器和前端

```text
MIGRATIONS_TEST_DSN=... MIGRATIONS_TEST_DSN_FRESH=... \
  go test -count=1 ./...
go vet ./...
  passed against PostgreSQL 16

fresh PostgreSQL app startup, partial-baseline migration,
Cloud v2 migration rerun, and control-plane integration
  passed

closed adapter pytest and Ruff
  passed

pnpm exec tsc --noEmit
pnpm check:i18n
pnpm check:cloud-checkout-currency
  passed; 7 checkout/currency cases
```

PostgreSQL 检查从空数据库开始，按顺序验证全部 34 个注册迁移、
Cloud v2 Free/Pro 种子、旧版套餐种子、Cloud 列/索引、支付回调约束、
New API outbox/所有权约束及可重复重跑。

## 跨服务和浏览器端到端验证

### 签名 Space 到 Core 的目录投影

使用隔离 Space PostgreSQL 数据库及已迁移 Core PostgreSQL 数据库：

1. Space 为固定 LangBot 实例签发签名 Manifest。
2. Space 在游标 5 返回目录快照，包含两个 Workspace、两个投影 Account 及 owner/admin 成员身份。
3. Core 在注入 Cloud Workspace 策略前验证签名、实例、发布版本、有效窗口及能力。
4. Core 存储两个 Workspace、全部活跃 Membership、两个投影 Account、快照覆盖范围、inbox 条目及游标 5。
5. 仅 Account 字段的投影修订与 Workspace 目录修订保持独立，跨 Workspace Account 冲突时拒绝执行。

### 真实浏览器 Cloud v2 流程

真实本地浏览器操作 Space 前端和后端：

1. 已有旧版 Pod 所有者登录，看到自动创建的 Free 个人 Workspace。
2. 页面展示 Free 和 Pro Workspace 套餐，同时保留旧版 Pro 实例卡片及其 Online 状态、URL、版本、计费周期及操作。
3. 通过配置的 EPay/支付宝支付渠道进行年度 Pro 结算，将显示的 USD 套餐价格重新报价为 `¥490.00 CNY`。
4. 浏览器到达 EPay 网关，参数为 `money=490.00`；仅支持 CNY 的渠道未收到 USD 金额。
5. 有效签名的 `TRADE_SUCCESS` 回调返回 `success`。
   完全相同的重放也返回 `success`，保留一个成功订单及一个 Pro Workspace 订阅。
6. 刷新支付状态清除待处理指示。页面随后显示 Pro 年度周期及托管沙箱权益，
   旧版 Pod 仍为 Online。

浏览器运行使用真实 Space UI 和 HTTP 处理函数。
其可丢弃本地开发工具仅在临时工作树中添加同源 Next.js rewrite；
运行后移除该工具变更。

旧版功能开关分支随后由 API/静态检查及生产构建覆盖：
`cloud_v2_enabled` 为 false 或缺失时渲染原始 Welcome/Pod 客户端；
web-config 请求失败时渲染显式重试，而非猜测部署模式。

### 刻意 Core 启动失败

Core 完成签名 Manifest 验证及目录投影，随后在 Box 就绪关卡停止，
因为当前 nsjail 后端无法证明硬 Workspace 字节/inode 配额执行。
连接器关闭及重连任务被干净回收；不再存在事件循环或协程未等待警告。

这是成功的拒绝启动验收结果，不是生产 Cloud 启动通过。

## 剩余生产激活关卡

以下关卡完成前，Cloud v2 必须保持禁用：

- Box 为 Workspace、Skill、root、home 及 tmp 存储提供并证明硬字节及 inode 配额。
- 插件安装可写数据获得运维人员持有的硬总磁盘配额。
- 插件及未来联网 Box 工作负载具有租户安全的出站/SSRF 策略。
- Plugin Runtime 添加抖动、全局重启并发限制及 Runtime 级熔断器，并通过系统性故障注入。
- M0 将 Core 和 Plugin Runtime 一同滚动更新，直至存在已认证 Runtime 接管或所有者租约/隔离协议。
- 支付操作增加定时对账及对陈旧 `processing` 订单、持久化永久履约冲突的告警。
- Cloud v2 订阅服务周期以不可变方式存储，并纳入已确认收入报告。
- 完成生产迁移 Job、备份/回滚、PostgreSQL 凭据/网络边界、水平副本故障注入、
  Workspace 发布/导出、删除及恢复语义。

这些关卡有意不添加租户专属服务。
在已有 Space、Core、Plugin Runtime、Box Runtime 和 PostgreSQL 组件中实现，
以保持架构目标：新增 Workspace 的静态成本接近零。
