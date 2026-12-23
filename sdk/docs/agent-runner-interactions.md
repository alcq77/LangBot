# Runner 结构化交互

结构化交互是 Runner Protocol v1 中不依赖特定服务商的能力。
Dify 人工输入、部署审批、远程执行框架提出的问题以及 CLI 权限确认均使用相同的 Host 契约。

## 清单

只有实际发起交互并恢复执行的 Runner 才应启用该能力：

```yaml
spec:
  capabilities:
    interactions: true
  permissions:
    interactions: [request]
    storage: [plugin]
```

Host 同时应用绑定的投递策略。清单声明不会绕过 Host 授权。

## 请求

当前 Runner 活跃时调用阻塞式 SDK 方法：

```python
from langbot_plugin.api.entities.builtin.runner import (
    InteractionAction,
    InteractionRequest,
)

result = await ctx.request_interaction(
    InteractionRequest(
        interaction_id="provider-neutral-correlation-id",
        kind="confirmation",
        title="Approve this operation?",
        actions=[
            InteractionAction(id="approve", label="Approve", style="primary"),
            InteractionAction(id="deny", label="Deny", style="danger"),
        ],
        fallback_text="Approval is required to continue.",
    ),
    timeout=600,
    on_unsupported="degrade",
)
if result.submission is not None:
    selected_action = result.submission.action_id
```

使用 `ctx.delivery.interactions` 检查当前交互界面支持的字段类型、操作样式、更新支持与字段数量限制。
始终提供纯文本回退。包含多个字段的表单要求原生卡片；Host 会拒绝这类结构的文本回退。

## 恢复执行

调用在同一次运行中等待，并返回 `InteractionResult`。
读取 `submission` 前先检查 `status`；超时不会产生提交数据。
Host 校验回调令牌、行动主体、字段、选项以及重复提交。
运行取消或 Host 重启时，待处理卡片会失效。

## 长运行进程

CLI 及执行框架协议可能在实时 stdin/stdout 通道内等待。
`ctx.request_interaction` 等待期间应保持进程存活，再将验证后的回答写回同一通道。
