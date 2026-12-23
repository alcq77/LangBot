# Tbox Agent

> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

`remove-think` 是严格布尔值（默认 `false`）。将其设为 `true` 可隐藏推理字段和 `<think>` 块，
包括拆分在不同流式片段中的分隔符；答案文本及工具调用内容仍保留。

## 概览

以 LangBot Runner 方式运行蚂蚁 Tbox 应用。

## 软件包信息

- **运行器 ID**：`plugin:langbot-team/TboxAgent/default`
- **版本**：`0.1.0`
- **仓库**：[https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/tbox-agent](https://github.com/langbot-app/LangBot/tree/master/plugins/Runner/tbox-agent)

## 能力

- **已启用**：`streaming`、`multimodal input`
- **未声明**：`tool calling`、`knowledge retrieval`、`interrupt`

## 配置

| 字段 | 类型 | 必填 | 默认值 |
| --- | --- | --- | --- |
| `api-key` | `secret` | 是 | 空 |
| `app-id` | `string` | 是 | 空 |
| `timeout` | `number` | 否 | `120` |

## Host 权限

- **`storage`**：`plugin`

## 安装与使用

1. 从 LangBot 插件市场安装插件。
2. 在流水线 Runner 选择器中选择下文所列的运行器 ID。
3. 依据配置表填写连接设置，在管理界面的密钥字段中保存凭据。

## 安全与限制

- Runner 只能使用当前运行已授权的 LangBot 资源。
- 可用性、模型能力和速率限制依赖外部服务。
- 高级行为及产品特定限制参见软件包根目录的完整中文 README。

## 原生运行器迁移说明

推理隐藏适用于流式 `thinking` 及非流式 `reasoningContent`。默认仍显示推理。
除非显式覆盖，流式选择遵循投递能力。服务商会话保留在有作用域的 `external.conversation_id` 中。
原生 `user_id=bot_uuid` 与插件基于行动主体的用户 ID 不等效，迁移时必须单独解决。

`timeout` 默认为 120 秒，必须为有限正数。
生成文字（包括隐藏推理）限制为 1 MiB 字符；Coze 和 Tbox 每个上传文件限制为 10 MiB。
从原生 Runner 迁移时，已有远程会话 ID 需显式执行带作用域的导入或重置。
这些源码变更不会发布或安装新插件版本。

### 服务商身份兼容（`user-id-source`）

它是流水线级 Runner 参数，而非插件全局配置。`sender` 仍是默认值。
若 `sender` 运行缺少 Host 行动主体或其值为空，会在任何上游请求前拒绝，
而非生成逐次运行的服务商用户；需要会话作用域的服务商用户时，显式选择 `legacy-bot`。
显式 `legacy-bot` 仅使用可信 Host 运行上下文保存原生服务商身份；
缺少身份时在任何上游请求之前失败，绝不回退到发送者或业务参数。
`legacy-bot` 原样使用 `conversation.bot_id`（无会话时使用 Host 运行时的 `bot_id`），无前缀。
服务商会话持久化仍由 Runner 负责。配置迁移不会导入旧会话 ID、线程、对话记录、待处理表单或文件；
请完成或取消待处理工作，或单独授权执行状态迁移。
修改存储的已有服务商会话身份，需显式决定重置或迁移。

## 专属运行时部署

本版本未签名并采用专属运行方式。[SHARED_RUNTIME.md](SHARED_RUNTIME.md) 中历史共享运行时说明不授予使用共享工作进程的资格。

Runner 将输入文件字节上传至 Tbox，并根据 MIME 类型，将返回的文件 ID 以 IMAGE、AUDIO、VIDEO 或 FILE 传入聊天。
每次上传限制为 10 MiB。支持的格式取决于已发布 Tbox 应用。

流式模式下，图像头通过应用、会话、消息和通道标识选择当前成功 Tbox 答案。
当 Host 授予投递权限时，Runner 返回 PNG、JPEG、GIF 或 WebP 字节（每张图像 10 MiB）。
默认通过 api.tbox.cn 下载。应用使用服务商 CDN 时，将 output-image-hosts 设置为其确切 HTTPS 主机名。
设置 output-files-enabled: false 可禁用投递。文本链接、非流式结果和生成文档没有图像投递契约。
