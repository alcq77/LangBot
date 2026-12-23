# GitHubKit — IM 中的 GitHub 工具箱

查询 GitHub、搜索仓库，并将仓库**事件**（提交/PR/问题/发布/星标/Fork）推送至任意聊天。
通过后台轮询 GitHub Events API 实现，因此**无须公网 Webhook 入口**，
适用于任何部署。

[简体中文](readme/README_zh_Hans.md)

## 命令

### 查询 / 集成
| 命令 | 说明 |
|---|---|
| `!gh repo <owner/repo>` | 仓库信息（星标/Fork/语言/许可证等） |
| `!gh issues <owner/repo> [open\|closed\|all]` | 问题列表 |
| `!gh prs <owner/repo> [open\|closed\|all]` | PR 列表 |
| `!gh issue <owner/repo> <number>` | 问题/PR 详情 |
| `!gh releases <owner/repo>` | 发布列表 |
| `!gh user <username>` | 用户信息 |
| `!gh search <keyword>` | 搜索仓库（按星标排序） |

也可以直接粘贴仓库 URL（`https://github.com/owner/repo`）。

### 事件推送（订阅）
| 命令 | 说明 |
|---|---|
| `!gh sub <owner/repo> [events...]` | 将事件订阅推送到此聊天 |
| `!gh unsub <owner/repo>` | 取消订阅 |
| `!gh subs` | 列出此聊天的订阅 |

事件类型（可多选，默认全部）：`push`（提交） / `pr` / `issue` / `release` / `star` / `fork`。

示例：
```
!gh sub langbot-app/LangBot push pr release
```
只有仓库出现新提交、PR 变化或新发布版本时才发送消息。

## 工作原理

- 每个安装首次调用时，插件启动该安装订阅专属的后台 `asyncio` 轮询器，
  按配置间隔获取 `GET /repos/{owner}/{repo}/events`。
  轮询器按安装绑定标识保存，并在 `on_installation_revoked` 中停止。
- 利用 `last_event_id` 去重，仅推送上次所见之后的事件；首次订阅时记录当前游标，
  不回填历史事件。
- 订阅（含 `bot_uuid` 与聊天目标）持久化在插件 KV 存储中，因此重启后仍可继续推送。

## 配置

- `language`（默认 `zh_Hans`）：所有机器人消息及事件推送通知的语言，`en_US` 或 `zh_Hans`。
- `github_token`：GitHub 个人访问令牌。**强烈推荐**，将速率限额由每小时 60 次提升为每小时 5000 次（事件轮询必需），并支持私有仓库。
- `poll_interval`（默认 120，最小 60）：轮询间隔（秒）。GitHub 会缓存事件流约 60 秒，
  设置更小的值没有帮助。
- `max_events_per_push`（默认 5）：每个仓库每次推送的最大事件数，防止停机后消息刷屏。

## 速率限制说明

无令牌时，匿名配额仅每小时 60 次，少量订阅仓库即可迅速耗尽。
生产使用务必配置令牌。

## 共享运行时

`manifest.yaml` 声明 `sharedRuntime: shared-runtime-v1` +
`componentModel: stateless-v1`，因此插件可部署于多租户共享工作进程：
每次调用读取配置，按安装划分订阅命名空间，且每个安装的轮询器在
`on_installation_revoked` 中停止。每次调用的状态、按绑定标识保存的状态及已知限制参见
[SHARED_RUNTIME.md](SHARED_RUNTIME.md)。本源码未通过认证。
