# Zalo Bot 适配器

内置 `zalo-omni` 适配器位于 `src/langbot/pkg/platform/adapters/zalo/`。它使用 [Zalo Bot Platform](https://bot.zaloplatforms.com/) JSON API，由社区维护（`spec.community_maintained: true`）。
轮询及 Webhook 交付共享事件转换器、有界去重缓存与顺序分发。适配器不接管注册至其他 URL 的 Webhook。

## 设置

| 字段 | 必填 | 含义 |
| --- | --- | --- |
| `token` | 是 | Zalo Bot 令牌，手动提供或通过二维码对话框填充 |
| `one-click-bind` | 否 | Zalo 私有机器人二维码流程的仅显示控件 |
| `connection_mode` | 否 | `auto`（默认）、`polling` 或 `webhook` |
| `webhook_url` | 否 | 仅显示。适配器依据可信实例配置及绑定的机器人 UUID 构建回调。 |

适配器直接调用 Zalo 的 `/agent/request-login` 及 `/agent/get-login-status` 端点。
WebUI 在 `/api/v1/platform/adapters/zalo/login` 下启动、轮询和取消会话。匹配的 `platform.setup.zalo.*` 操作要求 `resource.manage`。
由于状态响应一次性返回令牌，便不向 Agent 暴露这些操作。UI 处理授权，包括从 Workspace 助手调用的情况。现有机器人操作无需改变 SDK、MCP 或 lbctl 即接受适配器 ID 及配置。

## Cloud V2

Core 使用常规平台注册表，并在启动或轮询登录前检查 Workspace 权益。
拒绝 `platform.zalo`、`platform.zalo-omni` 或 `platform.zalo-eba` 中任一项均生效。降级后仍可取消。
登录会话在发起方 Core 上最多具有五分钟可用时间，限定在实例、Workspace、部署代次及主体范围。重启或部署变更后请求新二维码。
允许到 `bot.zaloplatforms.com`、`bot-api.zaloplatforms.com` 及 Zalo 使用的图片主机的出站 HTTPS。Space 维护自身的套餐目录并提供 `/platforms/zalo.svg`。

### Webhook 生命周期

Auto 仅在 Cloud 且已配置 HTTPS 前缀时选择 Webhook。Core 先检查 `api.webhook_prefix`，再检查 `api.extra_webhook_prefix`。
适配器检查 `getWebhookInfo`，并通过 `setWebhook` 注册自己的 URL 与新密钥。切换至轮询时，仅在 URL 精确匹配时调用 `deleteWebhook`。
关闭时不取消注册，因为替换进程可能已拥有路由。

统一端点检查机器人部署，适配器验证 `X-Bot-Api-Secret-Token` 请求头。成功响应确认内存准入（每机器人 32 条待处理更新，每请求 1 MiB）。队列满返回 503。
进程崩溃可能丢失待处理事件并重置去重缓存。机器人任务在 HTTP 请求范围之外消费队列。

第二轮 Linux 协议运行通过实际 Core 路由器及独立 Runtime 验证 Webhook 注册、未授权 POST 拒绝与重复交付。每个模拟会话均收到一条插件回复及一条流水线回显。Zalo 公网 HTTPS 交付仍未验证。

## 2026-12-14 验收

| 事件或组件 | 接收 | 发送 |
| --- | --- | --- |
| `message.received`、Source、Plain | plugin-e2e-protocol，私聊及群聊 | 文本到达两个模拟会话。Source 仅为元数据。 |
| At | 单元：群聊中与机器人账户名称匹配的文本 | 单元：仅可见文本 |
| Image 与混合消息链 | 单元：照片 URL 及配文 | 单元：通过 sendPhoto 有序发送文本与公开图片 URL |
| Unknown | 单元：无文本的不受支持内容 | 不支持，无原生发送方法 |
| AtAll、Voice、File、Quote、Face、Forward | 本集成不支持其结构化组件形式。贴纸回退为 Unknown。 | 不支持，未映射对应 Bot API 方法 |

| API | 证据 |
| --- | --- |
| send_message | 单元：按 2,000 字符拆分，保留组件顺序及 `raw.message_ids` 中所有已发送 ID |
| reply_message | plugin-e2e-protocol：即便与发送者不同仍使用原会话 ID，不支持原生引用 |
| reply_to_event | 单元：恢复的流水线回复使用保存的会话 ID，无原生引用发送 |
| call_platform_api / get_me | 通过 Core 的模拟 Bot API 标识及单元分发 |
| 其他可选方法 | 不支持，继承 SDK 错误。不支持编辑、删除、群管理或 Webhook 管理。 |

Linux 协议运行使用 `tests/e2e/utils/runner_runtime.py` fixture、`python -m langbot_plugin.cli.__init__ rt` 及 `python main.py --standalone-runtime`。
一次性测试副本仅将 Zalo API 源地址指向回环 HTTP 模拟器。二维码交换提供模拟令牌。打包的 `e2e/agent-runner-qa/welcome` 事件处理器将两条 `message.received` 事件（Source 与 Plain）记录到临时 `evidence.jsonl`，并调用 `event_reply`。
每个会话均收到处理器问候及 QA 流水线回显。没有破坏性调用。

`tests/unit_tests/platform/test_zalo_eba_adapter.py` 将私聊和群聊文本事件、路由及回复结果与 Telegram 适配器比较。
同时检查发现、监听器优先级、旧版交付、机器人过滤、重复抑制及关闭。
真实登录端点返回二维码 URL 及待处理代码 202。没有已授权账户时，真实手机同意及 plugin-e2e-ui / plugin-e2e-outbound 仍受阻。
使用 `ZALO_BOT_TOKEN` 且无竞争轮询器时执行 `uv run python tests/e2e/live_zalo_eba_probe.py`，进行辅助真实检查。
仅在测试会话中添加 `--reply`。记录写入 `data/temp/zalo_eba_probe.jsonl`。
