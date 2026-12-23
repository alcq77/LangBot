# ChatGPT / Codex 订阅

LangBot 的 **OpenAI Codex** 模型服务商使用 **Sign in with ChatGPT（使用 ChatGPT 登录）**及账户的 Codex 使用权益。
它独立于现有 OpenAI API 密钥服务商：订阅 ChatGPT 不会提供 OpenAI Platform API 密钥，也不会改变 API 密钥计费方式。

## 连接账户

1. 打开**模型**，选择**添加服务商**，选择 **OpenAI Codex**。
2. 输入服务商名称并选择**保存并登录**。授权前会先保存服务商，因此登录中断时可以从其设置重试。
3. 打开 OpenAI 授权链接，输入 LangBot 显示的一次性验证码。在 OpenAI 网站登录，而非在 LangBot 中登录。
4. 若 OpenAI 要求启用设备代码授权，请在 ChatGPT 账户安全设置中启用，或联系 Workspace 管理员。
5. 保持 LangBot 对话框打开，直到确认连接成功，再完成表单。
6. 使用现有的**扫描模型**或**添加模型**控件，测试模型并照常在流水线中选择它。该服务商只支持 LLM 模型。

设备代码流程也适用于在远程服务器或 Docker 中运行 LangBot：浏览器不需要访问服务器上的 localhost OAuth 回调。远程访问时，请通过 HTTPS 提供 LangBot 管理面板。

账户的模型目录为权威来源。其他地方列出的或手动输入的模型不代表此账户有访问权限。扫描错误会如实报告，不会替换为虚构的可用模型列表。

## 重新连接与断开连接

打开服务商的现有设置，即可重新登录或断开连接。LangBot 自动刷新即将过期的访问令牌。刷新授权被撤销或失效时需要再次登录；临时网络故障不代表授权已撤销。

**断开连接**会移除该服务商在本地存储的授权。不会将账户从其他应用退出，也不会在全局撤销账户授权。取消待处理登录独立于断开已有账户连接。删除服务商也会删除其授权；仍需遵守先移除模型的常规规则。

已保存服务商可以保持断开状态。此时扫描或调用会返回需要登录的错误；LangBot 不会无声切换至付费 API 密钥计费。

## 用量及部署边界

调用消耗所连接账户包含的 Codex 使用额度，仍受 OpenAI 套餐限制、模型可用性、Workspace 策略及条款约束。LangBot 记录的 token 数表示请求用量，并非剩余订阅额度或 OpenAI 账单的测量值。

将此集成用于自己已授权的账户及可信工作流程。第三方登录支持并不意味着获准汇集账户、转售订阅额度或将单个订阅作为共享 API 服务再分发。对于公开或商业多用户服务，请使用适当的 OpenAI API 或另行获授权的企业协议。
服务商仍为 LangBot 中的 Workspace 资源：连接个人账户前，请考虑哪些人可以调用其模型。

## 凭据处理及 API 接口

- OAuth 凭据与服务商 API 密钥分开存储于服务端。读取服务商与模型不返回 OAuth 访问、刷新或 ID 令牌。
- 授权使用固定 OpenAI 来源。Codex 服务商不接受自定义基础 URL 或手动提供的 API 密钥。
- 认证控件要求经过身份验证的 LangBot 浏览器用户在选定 Workspace 中拥有 `provider_secret.manage`。待处理授权尝试限定在 Workspace、服务商及发起用户范围。
- 浏览器存储不得包含 OAuth 令牌。应将服务端数据库及备份视作敏感应用数据。
- MCP 与 LangBot API 密钥不暴露仅浏览器可用的 OAuth 控件。Agent 可以通过现有工具检查已配置服务商和模型，但由人工在管理面板连接订阅。

服务商范围内的认证路由位于 `/api/v1/provider/providers/{uuid}/codex`：

| 方法 | 后缀 | 用途 |
| --- | --- | --- |
| GET | `/status` | 读取本地连接状态，不返回凭据 |
| POST | `/device` | 开始设备授权 |
| POST | `/device/poll` | 轮询发起用户的授权尝试 |
| DELETE | `/device/{authorization_id}` | 仅取消该待处理尝试 |
| DELETE | `/auth` | 删除本地授权 |

使用返回的轮询间隔和过期时间。过期尝试须重新开始。这些路由不是通用订阅转 API 网关。

## 参考资料

- [OpenAI Codex 认证](https://developers.openai.com/codex/auth)：ChatGPT 与 API 密钥访问及设备代码登录。
- [Hermes Agent 服务商](https://hermes-agent.nousresearch.com/docs/integrations/providers/)：订阅设备认证及刷新恢复。
- [OpenClaw OpenAI 服务商](https://docs.openclaw.ai/providers/openai)：订阅与 API 密钥路由的区别。
- [New API](https://github.com/QuantumNous/new-api)：Codex 协议兼容性参考；此处不采用其网关/账户池产品模式。

## 中文快速说明

在「模型」中添加提供商，选择 **OpenAI Codex**，填写名称并点击「保存并登录」。打开 OpenAI 授权页面，输入 LangBot 显示的一次性验证码，完成授权后回到原对话框。随后照常扫描或添加模型、测试模型，并在流水线中选择它。

无需填写 API Key，也无需为远程服务器配置 localhost 回调。登录中断后可以从该提供商的设置中重试；断开连接只删除 LangBot 中保存的授权。调用消耗所登录账号的 Codex 额度，受账号实际权限和 OpenAI 限制约束，不会自动转用按量付费的 OpenAI API。

此功能用于自己的授权账号及可信工作流，不应将个人订阅作为面向多个用户转售或共享的 API 服务。提供商仍是 LangBot 工作空间内的资源，连接个人账号前请确认模型的使用范围。
