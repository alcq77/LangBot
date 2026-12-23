# Telegram 4.11 适配器验收

2026-10-11 使用计算机操作，通过 Telegram Web 客户端及 LangBot WebUI 进行验证。
机器人注册、机器人配置、处理器绑定、群成员变更与测试消息均通过 UI 执行。
未通过直接 Bot API 调用或数据库变更模拟验收流量。

## 环境

- Core 4.11.0rc2、SDK 0.7.11rc2，均位于各自主分支。
- OSS 开发模式，独立 Plugin Runtime 及独立 Docker 支持的 Box Runtime。
- 专用新 Telegram 机器人及专用测试群；未使用无关会话。
- 流水线与 Agent：LocalAgent 使用 gemini-3-flash-preview。插件处理器：RunnerDemo community 与 observer。

## 真实消息覆盖

| 路径 | 验证 |
| --- | --- |
| 流水线私聊文本 | TG-P01 收到真实回复。 |
| 流水线群聊文本与流式 | TG-G04 与 TG-STREAM05；观察到部分输出从 12 行增长至 22 行再至 60 行，以 STREAM-END 结束。 |
| 流水线私聊流式 | TG-PRIVATE-STREAM10；观察到 8 行部分输出发展为 80 行完整输出及 STREAM-DONE。 |
| 流水线入站图片 | TG-IMG01 正确识别合成图片左半红色、右半蓝色。 |
| 流水线入站文件 | TG-FILE01 读取标记 TG-FILE-7319，并计算 17 + 25 + 38 = 80。 |
| 流水线出站媒体 | TG-FILE07 将真实绿色 PNG 及 verified.txt 作为 Telegram 附件发送。 |
| 无效图片兜底 | TG-FALLBACK08 各交付一次 a-check.txt 及刻意构造的 9 字节无效 PNG（以文档方式发送），未重发前一个文件。 |
| Agent 私聊及群聊 | TG-A01/A02/A03 与 TG-COEXIST01 验证 event_reply 及真实交付。历史会话措辞影响早期回复；后续媒体测试使用明确的当前指令。 |
| Agent 群聊图片输入 | TG-AGENT-GIMG02 正确识别左红/右蓝。 |
| Agent 群聊文件输入/输出 | TG-AGENT-GFILE01 读取标记及总和，并交付 result.txt（27 字节）；运行耗时 10.72 秒。下载 Telegram 附件并验证内容：Code: TG-FILE-7319 和 Sum: 80。 |
| Agent 群聊图片输出 | TG-AGENT-GOUT01 使用 Box 生成真实 64x64 PNG，以照片形式交付，耗时 12.96 秒完成。 |
| 插件私聊/群聊文本 | 修复 MessageResult 后，TG-PLUGIN-P02 与 TG-REACTION-02 的回显回复成功交付且运行完成。 |
| 插件附件事件 | community 处理器独立记录 Image 与 File 组件，运行完成。没有其命令前缀时有意不回复。 |
| 独立订阅 | TG-COEXIST01 同时产生插件回复与 Agent 回复。 |

Agent event_reply 是完整发送，而非 token 流式。
RunnerDemo community 提供进度日志，但没有流式或生成媒体命令；这些输出改由流水线及 Agent 测试。
这并不表示每个处理器均实现所有输出模式。

## 真实事件覆盖

| 事件 | UI 操作及观察结果 |
| --- | --- |
| message.received | 发送私聊/群聊文本及附件。 |
| message.edited | 编辑 TG-EDIT01；Agent 报告真实编辑事件。 |
| message.reaction | 添加再移除点赞；observer 载荷保留表情，is_add 为 true/false。 |
| group.member_joined | 加入现有专用测试机器人；observer 记录事件，community 发送欢迎消息。 |
| group.member_left | 移除该测试机器人；事件 is_kicked 为 true，community 发送离开通知。 |
| group.member_banned | 限制该测试机器人的发送权限；observer 记录限制事件。 |
| bot.invited_to_group | 重新加入 QA 机器人；observer 在 10:04:12 完成。 |
| bot.removed_from_group | 在限制状态下移除 QA 机器人；observer 在 10:03:55 完成。 |
| bot.muted | 禁用发送权限；修复后无限期时长为 null。 |
| bot.unmuted | 恢复发送但保留另一限制；observer 在 10:02:29 完成。 |
| platform.specific | 改变管理员状态；observer 记录 my_chat_member_updated。 |

覆盖每个声明的事件类型，但非所有可能的 Telegram 平台专属子类型。仅管理员可用的更新在专用群组中使用最小管理员角色测试。
被禁言/移除时回复，不视为预期成功操作。

## 验收驱动的修复

1. 构建 Agent 协议上下文前规范化数字会话 ID。
2. Telegram 发送/回复返回 MessageResult，避免成功交付后插件操作解码失败。
3. 交付终态流式附件，并在仅附件完成时移除空 Thinking 占位符。
4. 对已知 Telegram 图片编码/尺寸拒绝回退至文档交付，保留已完成的交付。
5. 使用正确关键字参数注册 MessageReactionHandler，避免意外按会话 ID 过滤。
6. 保留被移除的表情并区分添加与移除。
7. 将 Telegram 以 Unix epoch 表示的限制到期视为无限期；有限时长从事件时间计算。
8. 识别部分解除禁言及从限制状态移除。

## 自动化及文档验证

- Telegram 旧版/新版适配器、原生流式完成、Omni 一致性及 Agent 事件优先协议的 134 项针对性测试通过。
- Ruff 与 git diff 空白检查通过。
- 中文、英文及日文 Telegram 指南更新处理器选择、隐私模式、权限、流式/媒体边界、事件语义及故障排查。
- 三份指南均包含脱敏真实群组截图；在本地构建文档中验证渲染图片。
- 文档测试与生产静态构建通过（38 项 Node 测试；19 项 Python 测试，含一次跳过；31 项静态构建测试）。

同步文档主分支后，迁移测试中的过期钉钉截图断言更新以匹配当前指南；完整文档测试集再次通过。

较早模型观察到的服务商专属错误与适配器故障区分；成功验收使用上述模型。
此验证不声称兼容每种模型服务商、Telegram 更新子类型或插件实现。
