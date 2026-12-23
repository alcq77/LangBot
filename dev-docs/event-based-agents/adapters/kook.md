# KOOK EBA 适配器

## 状态

KOOK 已迁移至 EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/kook/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
└── types.py
```

适配器注册为 `kook-omni`。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `token` | 是 | `""` | KOOK 机器人令牌。 |
| `enable-stream-reply` | 是 | `false` | 为共享平台配置兼容性保留。 |

## 事件

| 事件 | 证据 | 说明 |
|-------|----------|-------|
| `message.received` | `plugin-e2e-ui` | 真实 KOOK UI 频道消息以 `MessageReceivedEvent` 到达 `EBAEventProbe`。 |
| `platform.specific` | `plugin-e2e-ui` | 没有通用 EBA 映射的 KOOK 网关事件以 `PlatformSpecificEventReceived` 到达 `EBAEventProbe`。 |

## 通用 API

| API | 证据 | 说明 |
|-----|----------|-------|
| `send_message` | `plugin-e2e-outbound` | 探测插件通过 SDK `send_message` 发送频道消息；KOOK 返回消息 ID。 |
| `reply_message` | `unit` | 当来源消息 ID 可用时支持 `reply_msg_id` 及可选引用回复。 |
| `get_message` | `plugin-e2e-outbound` | 探测插件获取缓存触发消息。 |
| `get_group_info` | `plugin-e2e-outbound` | 探测插件收到缓存 KOOK 频道信息。 |
| `get_group_list` | `plugin-e2e-outbound` | 探测插件收到适配器观察到的缓存频道/群实体。 |
| `get_group_member_info` | `plugin-e2e-outbound` | 探测插件收到作为群成员的缓存发送者信息。 |
| `get_user_info` | `plugin-e2e-outbound` | 探测插件收到缓存发送者用户信息。 |
| `get_friend_list` | `plugin-e2e-outbound` | 探测插件收到缓存用户。 |
| `upload_file` | `unit` | 使用 KOOK `asset/create` 并返回 URL/ID。 |
| `get_file_url` | `unit` | 在适配器路径内 KOOK 媒体 ID 类似 URL；原样返回 ID。 |
| `delete_message` | `unit` | 调用 KOOK 删除端点。仍需要真实权限验证。 |
| `forward_message` | `plugin-e2e-outbound` | 探测插件通过 SDK `send_message` 发送扁平化转发内容。 |
| `call_platform_api` | `plugin-e2e-outbound` | 探测插件通过 SDK `call_platform_api` 调用安全 KOOK 平台专属 API。 |

## 平台专属 API

| 操作 | 证据 | 说明 |
|--------|----------|-------|
| `get_current_user` | `plugin-e2e-outbound` | 探测插件调用 `user/me`。 |
| `get_user` | `plugin-e2e-outbound` | 探测插件对触发发送者调用 `user/view`。 |
| `get_channel` | `plugin-e2e-outbound` | 探测插件对触发频道调用 `channel/view`。 |
| `get_guild` | `plugin-e2e-outbound` | 探测插件调用 `guild/view`；网关 URL 对令牌查询值脱敏。 |
| `get_gateway` | `plugin-e2e-outbound` | 探测插件调用 `gateway/index`；返回令牌查询值已脱敏。 |
| `send_direct_message` | `unit` | 调用 `direct-message/create`。 |

## 组件

| 组件 | 接收证据 | 发送证据 | 说明 |
|-----------|------------------|---------------|-------|
| `Source` | `plugin-e2e-ui` | 不适用 | 保留 KOOK 消息 ID 及时间戳。 |
| `Plain` | `plugin-e2e-ui` | `plugin-e2e-outbound` | 文本与 KMarkdown 表示为通用纯文本。 |
| `At` | `plugin-e2e-ui` | `plugin-e2e-outbound` | KOOK `(met)<id>(met)` 提及映射为通用 `At`。 |
| `AtAll` | `unit` | `plugin-e2e-outbound` | KOOK `(met)all(met)` 映射为通用 `AtAll`；真实入站 UI AtAll 未测试。 |
| `Image` | `unit` | `unit` | 仅基于 URL/图片 ID 的路径；真实渲染尚需验证。 |
| `Voice` | `unit` | `unit` | 仅基于 URL 的路径；真实渲染尚需验证。 |
| `File` | `unit` | `unit` | 仅基于 URL 的路径；上传 API 独立暴露。 |
| `Forward` | `unit` | `unit` | 出站转发扁平化；当前旧版实现不暴露入站结构化转发。 |
| `Unknown` | `unit` | 不适用 | 不支持的 KOOK 消息类型成为 `Unknown` 或 `PlatformSpecificEvent`。 |

## 验收记录

测试日期：2026 年 6 月 4 日。

插件 E2E 于 2026 年 6 月 4 日使用 `EBAEventProbe`、SDK 独立运行时、KOOK WebSocket 适配器及真实 KOOK 频道 UI 消息完成验证。

证据：

- JSONL：`data/temp/kook_eba_plugin_probe.jsonl`
- 插件日志：`data/logs/eba-probe-kook.log`

观察并验证：

- 一条真实 KOOK UI 频道消息以 `MessageReceived` 到达插件，包含 `bot_uuid=7ab5b065-6e4e-4def-95f0-3c265366e26f`、`adapter_name=kook`、通用发送者/群/会话字段及通用 `MessageChain` 组件。
- KOOK 网关专属事件以 `PlatformSpecificEventReceived` 到达插件。
- 探测插件调用 SDK `send_message`；KOOK 为文本、At、AtAll、图片 URL/base64 兜底路径、引用兜底、文件兜底及扁平化转发用例返回消息 ID。
- 探测插件通过 SDK 路径调用通用 API 方法：`get_message`、`get_user_info`、`get_friend_list`、`get_group_info`、`get_group_list` 及 `get_group_member_info`。
- 探测插件通过 SDK `call_platform_api` 调用安全 KOOK 平台专属 API：`get_current_user`、`get_user`、`get_channel`、`get_gateway` 及 `get_guild`。

KOOK 自 2026-12 起由社区维护（LANG-779）：官方测试集不再覆盖它，相关单元测试已移除。参见 `src/langbot/pkg/platform/adapters/kook/README.md`。

受阻或部分覆盖的事项：

- 图片、文件、语音、AtAll、引用及转发的 `plugin-e2e-ui` 入站覆盖。
- KOOK UI 内图片/文件/语音渲染的 `plugin-e2e-outbound` 视觉验证。KOOK 返回消息 ID，但本轮未进行 UI 检查。
- `reply_message` 及 `delete_message` 的真实权限验证。
- 除删除外，未声明破坏性或权限敏感 API；在安全测试数据可用前，KOOK 禁言/踢出/离开保持显式 `NotSupportedError` 路径。
