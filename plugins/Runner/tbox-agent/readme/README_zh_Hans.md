# Tbox Agent

> **社区维护。** 该插件不由 LangBot 团队维护，保留在仓库中供现有用户使用，由社区维护。官方团队不负责修复其缺陷、测试或保证兼容性，自动化测试及认证不覆盖该插件。欢迎社区提交 PR。
>
> **社区维护。** 本插件不由 LangBot 官方维护，保留在仓库中供现有用户继续使用，由社区维护。官方不负责修复问题、不做测试，也不保证兼容性，自动化测试和认证不覆盖本插件。欢迎社区提交 PR。

`remove-think` 为严格布尔值（默认 `false`）。设为 `true` 可隐藏推理字段和 `<think>` 块，支持跨流式分块边界，保留正文及工具内容。

Tbox Agent 将蚂蚁百宝箱应用接入 LangBot 运行器。插件调用 Tbox SDK，把 LangBot 文本和图片输入发送给目标应用，并将流式结果转换为 Runner Protocol v1 消息。

它适合已经在百宝箱中完成应用编排、希望通过 LangBot 统一接入聊天渠道的场景。

## 运行器 ID

`plugin:langbot-team/TboxAgent/default`

## 主要能力

- 支持蚂蚁百宝箱应用调用。
- 支持流式输出。
- 支持文本和图片多模态输入。
- 支持请求超时和错误映射。
- 在 Host 管理的插件存储范围内运行。

## 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `api-key` | `secret` | 是 | 空 | Tbox API key |
| `app-id` | `string` | 是 | 空 | 百宝箱应用 ID |
| `timeout` | `number` | 否 | `120` | 请求超时秒数 |

## 多模态输入

runner 会把 LangBot 输入中的图片 URL 或 base64 图片转换为 Tbox SDK 支持的消息结构。最终能否正确识别图片取决于目标百宝箱应用及其模型能力。无法转换的附件会以可诊断方式处理，不会直接暴露运行机器文件路径。

## LangBot 资产回调限制

当前插件不支持通过 SDK Asset Gateway 让 Tbox 反向调用 LangBot 工具。原因是：

- Tbox 外部 MCP 插件目前要求旧版 HTTP+SSE 传输。
- LangBot SDK Asset Gateway 实现的是 Streamable HTTP `POST /mcp`。
- Tbox 的 MCP URL 是静态配置，也没有已确认的每次运行 token 注入通道。

因此两端传输和授权模型不兼容。未来需要 Asset Gateway 增加 SSE endpoint，或 Tbox 支持 Streamable HTTP 和动态运行 token 后，才能安全接入。

## 安全说明

- API key 使用密钥字段保存。
- 不要在 prompt、日志或普通字符串字段中写入长期凭据。
- `timeout` 应根据应用复杂度设置，避免长任务过早终止。
- 插件不会把未授权的 LangBot 工具或 Host 内部 API 暴露给 Tbox。

## 开发检查

```bash
uv run --no-sync pytest -q
uv run --no-sync ruff check .
```

### 供应商身份兼容性（`user-id-source`）

这是每流水线 Runner 参数，不是插件全局配置。`sender` 仍为默认值。
Host actor 缺失或为空的 `sender` 运行在任何上游请求之前被拒绝，而非为每次运行生成供应商用户；需要会话范围供应商用户时，显式选择 `legacy-bot`。
显式 `legacy-bot` 仅使用可信 Host 运行上下文保留原生供应商身份；身份缺失在任何上游请求之前失败，永不回退至发言者或业务参数。
`legacy-bot` 精确使用 `conversation.bot_id`（没有对话时使用 Host runtime `bot_id`），不加前缀。
供应商对话/会话持久化仍由 Runner 负责。配置迁移不会导入旧对话 ID、线程、转录、待处理表单或文件；完成/取消待处理工作，或进行单独授权的状态迁移。变更现有已存供应商对话的身份要求显式重置/迁移决策。

本轮输入附件通过百宝箱文件上传接口传输原件，并在对话中依 MIME 类型传入 IMAGE、AUDIO、VIDEO 或 FILE 的文件 ID。每件上限 10 MiB，供应商是否解析具体格式取决于已发布的应用。

在流式运行中，百宝箱返回 image 类型的回答后，Runner 根据本轮应用、会话、消息和 lane 从成功消息取回图片，并按 Host 授权发送。支持 PNG、JPEG、GIF 和 WebP，最多 10 MiB/张。下载默认限于 api.tbox.cn；若使用供应商 CDN，在 output-image-hosts 中填写实际使用的 HTTPS 完整域名。设置 output-files-enabled: false 可关闭。普通文本链接、非流式结果和通用工作簿没有这项图片回传协议。
