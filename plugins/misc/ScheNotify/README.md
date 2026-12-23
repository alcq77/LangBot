# ScheNotify

使用自然语言设置定时通知

## 功能

ScheNotify 是一款 LangBot 插件，让用户通过与 LLM 的自然语言交互设置定时提醒。

### 主要功能

- **自然语言交互**：通过 LLM 理解用户的日程意图
- **智能时间解析**：自动获取当前时间并计算提醒时间
- **多语言支持**：支持中英文提醒消息
- **日程管理命令**：查看及删除已计划的提醒
- **自动通知**：在设定时间自动发送提醒消息

## 配置

### 语言设置

可在插件配置中选择提醒消息的语言：

- `zh_Hans`（简体中文）- 默认
- `en_US`（英语）

### 时区设置

将 `timezone` 设为所在时区。其对每个工具及命令生效：`get_current_time_str` 返回该时区的当前时间，传给 `schedule_notify` 的时间按该时区解释，`!sche` / `!dsche` 也按该时区显示提醒时间。

- IANA 时区名，例如 `Asia/Shanghai`、`America/New_York`、`Europe/London`
- `UTC`，或固定偏移，如 `UTC+8`、`UTC-05:30`
- 留空（默认）：服务器本地时区

## 使用

### 1. 通过 LLM 设置提醒

直接使用自然语言告诉 LLM 你的日程：

**示例：**
```
Remind me to have a meeting at 3 PM tomorrow
Remind me to submit the report at 9 AM the day after tomorrow
Remind me to have lunch at 12 PM next Monday
Remind me about Christmas dinner at 2024-12-25 18:00
```

LLM 会自动：
1. 调用 `get_current_time_str` 获取当前时间
2. 解析时间表达并转换为标准格式
3. 调用 `schedule_notify` 创建提醒

### 2. 查看已计划的提醒

使用命令查看所有已计划提醒：

```
!sche
```

示例输出：
```
[Notify] Scheduled reminders:
#1 2024-12-25 18:00:00: Christmas dinner
#2 2024-12-26 09:00:00: Submit report
```

### 3. 删除提醒

使用命令删除指定提醒（使用 `!sche` 返回的序号）：

```
!dsche i <number>
```

示例：
```
!dsche i 1   # Delete the 1st reminder
```

## 组件

### 工具

1. **get_current_time_str** - 获取当前时间
   - 返回格式：`YYYY-MM-DD HH:MM:SS (<timezone>)`，如 `2026-01-01 08:00:00 (Asia/Shanghai, UTC+08:00)`
   - LLM 设置提醒前必须先调用此工具

2. **schedule_notify** - 设置定时通知
   - 参数：时间字符串、提醒消息
   - 自动从 Tool 的 session 参数获取会话信息

### 命令

1. **sche**（别名：s）- 列出所有已计划的提醒
2. **dsche**（别名：d）- 删除指定提醒

## 技术细节

- 检查间隔：每 60 秒
- 时间精度：分钟级（每分钟检查一次）
- 会话信息：通过 Tool 的 session 参数自动获取
- 持久化：目前使用内存存储（重启后丢失）

## 示例对话

**用户：** 明天下午 2 点提醒我开会

**LLM：** 好的，我会为你设置提醒。

*[LLM 调用 get_current_time_str]*
*[LLM 调用 schedule_notify(time_str="2024-12-26 14:00:00", message="Attend meeting")]*

**LLM：** 已设置！我会在 2024-12-26 14:00:00 提醒你：参加会议

*[次日下午 2 点]*

**机器人：** [Notify] Attend meeting

## 注意事项

- 提醒时间必须在未来，过去的时间会被拒绝
- 提醒消息发送到设置提醒时的同一个会话
- 列出与删除操作严格限制在设置提醒的会话（机器人 + 私聊/群聊 + 目标 ID），其他机器人或同 ID 的群聊设置的提醒不会被显示或删除
- 每个安装最多有 100 条待发送提醒，每条消息最多 2000 个字符
- 发送失败的提醒保留在队列中，并在下次检查时重试
- 重启插件后未发送的提醒将丢失（未来版本将支持持久化）

## 开发者信息

- 作者：RockChinQ
- 版本：0.2.0
- 插件类型：LangBot Plugin v1

## 许可证

LangBot 插件生态系统的一部分。
