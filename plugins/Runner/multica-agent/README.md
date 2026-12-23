# Multica Agent

直接从 LangBot 与选定的 [Multica](https://github.com/multica-ai/multica) 智能体聊天。

[简体中文](readme/README_zh_Hans.md)

每个 LangBot 会话绑定一个 Multica 聊天会话。
用户消息发送至该会话，由选定 Multica 智能体运行；runner 等待智能体回复并将其发回聊天。
同一会话可在 Multica 网页应用的 **Chat**（聊天）中查看。

## 会话中的文件

当前消息附件上传至目标 Multica 聊天会话，并在提交聊天任务时绑定。
智能体可以在该任务期间使用 `multica attachment upload <filename>`。
LangBot 返回 Multica 绑定到该任务助手回复的附件。
若 Multica 服务器将附件下载重定向至存储 CDN，请将 `attachment-download-origin` 设为其确切 HTTPS 源。
Runner 仅向配置的 Multica 服务器发送自己的 Multica 凭据。

当 Host 为运行授予权限时，默认启用文件返回。
将 `output-files-enabled` 设为 false 可独立于输入附件关闭文件返回。
文件传输需要支持上述 API 的 SDK 及服务版本。

## Runner ID

`plugin:langbot-team/MulticaAgent/default`

## 设置

1. 在 Multica 中创建个人访问令牌（设置 → API 令牌，`mul_...`）。
   聊天以令牌所有者身份创建，因此该用户必须能使用智能体。
2. 复制 Workspace UUID（`multica workspace list --output json`）。
   智能体只需名称；也可以使用 UUID。
3. 在 LangBot 流水线中选择 **Multica Agent** runner 并填写下列字段。
   智能体运行时（Multica daemon）必须在线才能回复。

## 插件设置

每次安装在插件设置页配置一次。

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| language | select | 否 | en_US | 插件自身聊天输出的语言：`en_US`、`zh_Hans`、`zh_Hant`、`ja_JP`、`es_ES`、`ru_RU`、`th_TH`、`vi_VN` |

- 仅影响该插件编写的文本：进度行、指令回复和错误消息。智能体答案及 Multica 自身错误文本原样透传。
- 不改变 LangBot 界面语言，后者为 Workspace 设置。
- 支持上述 8 种语言环境，其他任意值回退至英语。
  没有“跟随 Workspace 语言”选项：该功能需要每个安装都批准的额外 Workspace 权限。

## Runner 配置

| 字段 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| server-url | string | 是 | https://api.multica.ai | Multica API URL；自托管时使用自己的服务器 URL |
| api-token | secret | 是 | '' | Multica 个人访问令牌（`mul_...`） |
| workspace-id | string | 是 | '' | Multica Workspace UUID |
| agent | string | 否 | '' | 默认智能体，**名称或 UUID**；除非用户通过 `use` 选择（见下文），否则必填 |
| agent-id | string | 否 | '' | 自 0.2.0 起**弃用**。仅当 `agent` 为空时原样使用智能体 UUID；已有 0.1.x 流水线继续正常工作 |
| allow-agent-switch | boolean | 否 | true | 允许通过 `<prefix> use` 为每个会话选择智能体 |
| command-prefix | string | 否 | /multica | Runner 聊天指令前缀 |
| expand-issues | boolean | 否 | false | 显示消息提及问题的标题和概览（见下文） |
| timeout | integer | 否 | 600 | 等待回复的秒数 |
| poll-interval | number | 否 | 2 | 回复检查间隔秒数 |
| progress-mode | select | 否 | messages | `messages`：每次进度更新为独立消息，最后发送答案；`stream`：原位更新一条消息；`off`：仅答案（0.1.x 行为） |
| progress-interval | number | 否 | 15 | “仍在运行”更新间最少秒数（5–300） |
| progress-max-messages | integer | 否 | 4 | `messages` 模式每次运行最多进度消息数（1–20），不含答案 |

### 按名称选择智能体

UUID 直接使用。否则 runner 查询令牌可见的未归档智能体，
选择名称完全匹配（不区分大小写）的智能体，或者唯一名称包含该文本的智能体。
结果记录在会话中。如果多个智能体匹配，运行失败并列出编号候选；
回复 `/multica use <number>` 或使用完整 ID。
若无匹配项，列出前十个可见智能体名称。

## 聊天指令

| 指令 | 效果 |
| --- | --- |
| `/multica` | 显示当前智能体、会话和指令 |
| `/multica agents` | 列出令牌可见的智能体，附编号和短 ID |
| `/multica agents <keyword>` | 仅列出名称包含关键词的智能体 |
| `/multica find <keyword>` | 同 `agents <keyword>`；不带关键词时显示用法 |
| `/multica use <name or id>` | 将此会话切换至另一个智能体（新 Multica 会话）；名称歧义时回复编号候选 |
| `/multica use <number>` | 从最新的 `agents` / `find` / 候选列表按编号选择（有效期 10 分钟；回复注明所选智能体） |
| `/multica new` | 使用当前智能体开启新 Multica 聊天会话 |

`/multica` 还显示当前的 `progress-mode` 和 `language`。
纯数字 `use` 参数始终按列表编号解读。

## 进度输出

Multica 未暴露任务事件流：runner 仅能观测任务生命周期（排队、运行、完成）和已等待时间。
它看不到智能体正在运行的工具或步骤，因此进度不会声称超出此范围的内容。

在 `progress-mode: messages` 和 `language: en_US` 下，一次运行如下：

```
⏳ Submitted to Coder (task 3f2a9c1e)
▶️ Coder started
⏱ Still running · waited 45s
<the agent's answer, unprefixed>
```

排队任务改为报告 `⏱ Queued · waited Ns`。
“仍在运行”更新每 `progress-interval` 最多发送一次，且每次运行最多发送
`progress-max-messages` 条进度消息（包括超时、取消或失败时的收尾 `⚠️ ...` 行），再加答案。
部分平台限制单条用户消息可收到的回复数（QQ 官方机器人：5），
因此将 `progress-max-messages` 保持低于该上限；默认值 4 始终留有答案空间。

在不支持流式回复的平台（QQ、OneBot 等）的流水线中，
仅当 LangBot Core 包含 langbot-app/LangBot#2954 时，每条进度消息才作为独立回复投递；
此前 Core 版本只投递答案。

`progress-mode: stream` 将相同行写入一条消息，并在末尾附上答案。
不支持流式回复的平台在运行结束时一次收到该消息；此时使用 `messages`。

## 提及的问题

启用 `expand-issues` 后，包含问题标识符（如 `LANG-123`）的消息会在智能体答案之前收到卡片：

```
📌 LANG-123 Fix login timeout
Status: In progress · Priority: High
Users are logged out after five minutes...
https://multica.ai/langbot-app/issues/LANG-123
```

- 使用 runner 自己的服务器 URL、令牌及 Workspace。
  从该 Workspace 读取标识符前缀，故忽略 `GPT-5` 或其他 Workspace 的 `OPS-7`。
- 仅包含标识符的消息只收到卡片，不启动智能体任务。
- 遵循正常消息路径：群组中只有匹配机器人路由且通过群响应规则的消息到达 runner。
  要在未提及机器人时响应，从群路由中移除「机器人被 @提及」过滤器，并在群响应规则中添加正则表达式
  `.*LANG-\d+`。包含其他文本的消息随后也会运行智能体。
- 每条消息最多 3 个问题。未知问题跳过，查询失败（最多 10 秒）只记录日志。
  在 `messages` 模式中，卡片占用一个 `progress-max-messages` 槽位。
- 仅 Multica Cloud 包含链接。
- 所有能与机器人聊天的人都可以读取令牌可见的任何问题。

## 行为说明

- 智能体运行可耗时数分钟；当 `timeout` 到期时运行失败，但任务继续在 Multica 运行，回复在那里仍可见。
- 短暂 Multica 错误会重试。读取（智能体列表、回复检查）遇到网络错误、超时、429 及 5xx 时重试；
  回复检查失败不会结束运行：轮询持续到 `timeout`。
  仅当能够证明请求从未到达 Multica（连接被拒绝或 503）时才重发创建会话或发送消息，
  因此不会重复提交智能体任务。
- 未投递的回复不会丢失。runner 将每个已提交任务记录在会话状态中；
  若运行提前结束（LangBot 或 Plugin Runtime 重启、网络中断持续超过 `timeout`），
  则该会话中的下一条消息先投递标有 `↩️` 的迟到回复，再处理新消息。
  若早先任务仍运行，其回复在新消息轮次结束后发出。
  超过 24 小时的迟到回复丢弃；`/multica new` 丢弃待处理回复。
  在 `messages` 模式中，迟到回复占一个 `progress-max-messages` 槽位，保持每条消息的回复上限。
- 若保存的 Multica 会话已删除或归档，则创建新会话并重新发送消息一次。
- 在 Multica 中失败的智能体运行报告为带 Multica 失败文本的 LangBot 失败运行；
  已取消任务报告 `multica.no_reply`。
- 仅转发文本输入；附件不上传至 Multica。
