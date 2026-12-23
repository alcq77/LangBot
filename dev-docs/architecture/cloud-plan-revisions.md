## Cloud 套餐对比

`EntitlementSnapshot.plan_revision` 和 `monthly_bonus_credits` 是可选的已签名展示元数据。
Space 适配器使用 `plan_metadata=2` 启用这些字段。
`/api/v1/workspaces/current` 将它们作为 `current_plan` 公开，
同时返回快照的有效限额和功能开关。现有工作区权限检查及权益解析器保持权威地位。
准入及配额均不使用套餐名称或展示元数据。

即使目录中没有匹配套餐，对比对话框仍显示已购买的修订版本。
它比较资源限额、保留时间、额度、平台限制及功能开关；即使修订版本变化，权益相同也只使用一列。
缺少已签名元数据时，明确表示不可用。
已有付费套餐的购买链接指向 Space 订阅管理，其中再次检查权限、取消状态及修订版本适用资格。

这是为现有已认证响应增加展示信息，并非 Agent 操作。
Core 不增加 MCP 操作或账单修改。
应先部署匹配的 Core 快照模型，再更新 Space 适配器。

验证：

```sh
uv run pytest tests/unit_tests/cloud/test_entitlements.py tests/integration/api/test_workspaces.py -q
cd web
node --test tests/unit/cloud-plans.test.mjs tests/unit/plan-revisions.test.mjs
pnpm build
node tests/revisions/verify.mjs
```

浏览器运行器需要同级的 `space` 与 `core` 检出目录，采用隔离测试数据及模拟目录响应。
绝不向真实 Space 进行认证或发起真实付款，且测试后关闭自身启动的服务器。

已购买权益以卡片形式显示在现有水平可滚动套餐卡片区域，紧邻匹配的最新套餐之前。
不存在独立修订版本对比面板，历史价格也不会根据最新目录推断。

面向客户的展示使用订阅日期及“此套餐的最新限额”，不显示修订编号。
无关套餐和当前最新订阅均无对比标记。
Core 复用正常权益卡片内容，不添加差异行或高亮。
内部权益功能键不会显示为产品权益。可选的签名字段 subscription_started_at 表示当前订阅周期开始，
仅在权益修订版本匹配时返回；并非快照签发时间。plan_metadata=1 请求保留先前响应结构。
