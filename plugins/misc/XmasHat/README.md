# 圣诞帽（XmasHat）

[简体中文](readme/README_zh_Hans.md)

@机器人，它就会把戴上圣诞帽的头像发给你。如果你附上图片，就改为给那张图片戴帽子。
图片编辑模型负责处理，因此人物、画风和背景保持不变。

适合活动中的公开机器人：把机器人加入群聊，开启一次，之后每个 @机器人的人都会收到图片。

## 工作原理

1. 插件监听 `GroupNormalMessageReceived` 和
   `PersonNormalMessageReceived`。消息触发插件时，插件停止流水线的默认回复，让 Agent 保持安静。
2. 回复一条简短的“正在处理”消息。
3. 选取原图：
   - 如果消息中有图片，取第一张；
   - 否则使用发送者的头像：
     - **QQ 官方机器人**（`qqofficial`）：`https://q.qlogo.cn/qqapp/<appid>/<openid>/640`；
     - **OneBot / aiocqhttp**：`https://q1.qlogo.cn/g?b=qq&nk=<qq>&s=640`。

   QQ 的占位头像不到 3 KB。插件收到这种头像时，会要求用户改为发送图片。
4. 将图片和提示词发送到 OpenAI 兼容的
   `/chat/completions` 接口，并从响应中读取编辑后的图片。
   支持以下响应格式：
   - `content` 中的 Markdown data URL（New API / LangBot Models）；
   - `image_url` 内容块；
   - OpenRouter 风格的 `images` 列表；
   - 普通图片 URL。
5. 回复图片和配文。

## 触发条件

| 场景 | 触发条件 |
|-------|---------------|
| 任意会话 | 消息包含关键词（默认 `圣诞帽`、`戴帽`、`圣诞快乐`） |
| 群聊 | 只 @机器人、不带文字（`trigger_on_bare_at`） |
| `always_groups` 中的群聊 | 机器人收到的每条消息 |
| 通过开启口令打开的群聊 | 机器人收到的每条消息 |

在群中 @机器人 并发送完全匹配的 `开启圣诞帽模式`（默认 `enable_phrase`），即可开启当前群。
使用 `关闭圣诞帽模式` 关闭。
开关按机器人和群组存储在插件存储中，无须查询群 ID。
未触发插件的消息仍照常经过流水线。

## 配置

| 字段 | 默认值 | 说明 |
|-------|---------|-------------|
| `api_key` | — | 下方接口的密钥，可以使用 LangBot Models（Space）密钥。 |
| `api_base_url` | `https://api.langbot.cloud/v1` | OpenAI 兼容基础 URL。 |
| `model` | `gemini-3.1-flash-image-preview` | 在聊天补全中返回图片的图片编辑模型。 |
| `prompt` | 圣诞帽提示词 | 与图片一同发送的编辑指令。 |
| `keywords` | `圣诞帽`、`戴帽`、`圣诞快乐` | 触发词。 |
| `always_groups` | `[]` | 每条消息都触发的群 ID 列表。 |
| `enable_phrase` / `disable_phrase` | `开启圣诞帽模式` / `关闭圣诞帽模式` | 群开关口令。 |
| `trigger_on_bare_at` | `true` | 群聊中只 @机器人、不带文字时触发。 |
| `qq_appid` | `""` | 用于头像 URL 的 QQ 官方 AppID。留空时从机器人配置读取。 |
| `cooldown_seconds` | `20` | 每用户冷却时间。 |
| `max_concurrency` | `8` | 同时进行的生成数量，超出的请求等待。 |
| `waiting_text` / `done_text` | 中文默认文案 | “正在处理”回复与配文。值为空则不发送。 |

## 权限

- `bot.read`：读取机器人的适配器类型和 QQ AppID。
- `storage.plugin`：存储哪些群已开启。

## 说明

- 一次生成大约耗时 10–25 秒。插件重试一次。仍然失败时，用户会收到友好提示；错误绝不会发送到聊天中。
- QQ 官方 API 对每条消息只允许少量被动回复。本插件最多发送三条（等待提示、图片、配文）。
- 头像与图片仅发往你配置的接口，不写入磁盘。

## 开发

```sh
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt pytest pytest-asyncio
.venv/bin/python -m pytest tests -q
lbp build --output ../../../dist   # run inside this directory
```
