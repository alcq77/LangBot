# 企业微信客服 EBA 适配器

## 状态

企业微信客服现具有 EBA 适配器目录：

```text
src/langbot/pkg/platform/adapters/wecomcs/
├── adapter.py
├── api_impl.py
├── event_converter.py
├── manifest.yaml
├── message_converter.py
├── platform_api.py
└── types.py
```

适配器注册为 `wecomcs-omni`。它与常规企业微信应用消息（`wecom-omni`）
及企业微信智能机器人（`wecombot-omni`）独立。

## 配置

| 字段 | 必填 | 默认值 | 说明 |
|-------|----------|---------|-------------|
| `webhook_url` | 否 | `""` | 复制到企业微信客服回调设置中的统一 Webhook URL。 |
| `corpid` | 是 | `""` | 企业微信企业 ID。 |
| `secret` | 是 | `""` | 用于访问令牌的客服密钥。 |
| `token` | 是 | `""` | 客服回调令牌。 |
| `EncodingAESKey` | 是 | `""` | 客服回调加密密钥。 |
| `api_base_url` | 否 | `https://qyapi.weixin.qq.com/cgi-bin` | 企业微信 API 基础 URL；可针对代理/私有网络部署覆盖。 |

## 事件

| 事件 | 状态 | 备注 |
|-------|--------|-------|
| `message.received` | 插件 E2E UI 已覆盖文本 | 单元测试中，文本、图片、文件及语音载荷转换为通用 EBA 消息组件。2026 年 5 月 27 日，真实微信客户侧 UI 文本到达 `EBAEventProbe`。 |
| `platform.specific` | 单元测试覆盖 | 非消息或未知客服载荷转换为结构化 `PlatformSpecificEvent` 记录。 |

## 通用 API

| API | 状态 | 备注 |
|-----|--------|-------|
| `send_message` | 插件 E2E 覆盖出站 | 仅私聊/个人目标。 `target_id` 必须为 `external_userid|open_kfid`。已实现文本和图片；明确不支持语音/文件。 |
| `reply_message` | 插件 E2E 部分覆盖 | 使用原始 `source_platform_object` 通过客服 `kf/send_msg` 回复。流水线回复路径到达发送 API，但开发账户随后触及企业微信 `95001 send msg count limit`。 |
| `get_message` | 插件 E2E 覆盖缓存获取 | 根据消息 ID 返回缓存的入站 `MessageReceivedEvent`。 |
| `get_user_info` | 插件 E2E 覆盖 | 优先使用缓存事件用户，随后调用客服 `customer/batchget`。 |
| `get_friend_list` | 插件 E2E 覆盖，部分支持 | 返回此适配器实例见过的客户用户。 |
| `call_platform_api` | 单元测试覆盖 | 见下文平台专属 API。 |
| `edit_message` / `delete_message` | 不支持 | 企业微信客服在此适配器中未提供机器人发送消息的通用编辑/删除端点。 |
| 群组/成员/管理 API | 不支持 | 此处处理的客服会话是私有客户会话，而非群聊。 |
| `upload_file` / `get_file_url` | 不支持 | 出站图片内部使用媒体上传；不暴露可移植文件 URL 通用 API。 |

## 平台专属 API

| 操作 | 状态 | 备注 |
|--------|--------|-------|
| `check_access_token` | 单元测试覆盖 | 检查当前访问令牌是否存在。 |
| `refresh_access_token` | 单元测试覆盖 | 刷新客服访问令牌。 |
| `get_customer_info` | 单元测试覆盖 | 根据 `external_userid` 调用客服客户查询。 |

## 消息组件

接收：

| 组件 | 状态 | 备注 |
|-----------|--------|-------|
| `Source` | 单元测试覆盖 | 使用客服 `msgid` 和 `send_time`。 |
| `Plain` | 单元测试覆盖 | 保留文本载荷内容。 |
| `Image` | 单元测试覆盖 | 使用已有 SDK 图片下载路径生成的 base64 数据 URL。 |
| `Voice` | 单元测试覆盖 | 将暴露的语音媒体 ID 映射至通用 `Voice.voice_id`；实时 UI 证据待补充。 |
| `File` | 单元测试覆盖 | 将暴露的文件媒体 ID/名称/大小映射至通用 `File`；实时 UI 证据待补充。 |
| `Quote`、`At`、`AtAll`、`Face`、`Forward` | 入站不支持 | 当前客服 SDK 事件模型未将这些项暴露为结构化入站字段。 |
| `Unknown` | 单元测试覆盖 | 不支持的消息类型在消息转换时成为 `Unknown`，或在事件层面成为 `platform.specific`。 |

发送：

| 组件 | 状态 | 备注 |
|-----------|--------|-------|
| `Plain` | 插件 E2E 覆盖出站 | 通过 `kf/send_msg` 文本发送。 |
| `Image` | 插件 E2E 覆盖出站 | 以企业微信图片媒体上传，并通过 `kf/send_msg` 图片发送。 |
| `Quote`、`At`、`AtAll`、`Forward` | 回退由单元测试覆盖，实时测试部分阻塞 | 尽可能扁平化为文本。5 月 27 日遍历中，文本/图片成功发送后，后续文本发送触及企业微信 `95001 send msg count limit`。 |
| `Voice`、`File`、`Face` | 不支持 | 适配器抛出 `NotSupportedError`；未实现经过测试的客服发送路径。 |

## 单元验证

覆盖方式：

```bash
PYTHONPATH=/path/to/LangBot/sdk/src uv run pytest tests/unit_tests/platform/test_wecomcs_eba_adapter.py
```

2026 年 5 月 27 日结果：`10 passed`。

此工作区需要本地 `PYTHONPATH`，因为 LangBot venv 内安装的 SDK 包不包含较新的
`langbot_plugin.api.entities.builtin.platform.errors` 模块；
已有 EBA 适配器测试也需要相同 SDK 覆盖设置。

## 实时探针

辅助直接适配器探针：

```bash
PYTHONPATH=/path/to/LangBot/sdk/src uv run python -m py_compile tests/e2e/live_wecomcs_eba_probe.py

WECOMCS_CORPID=... \
WECOMCS_SECRET=... \
WECOMCS_TOKEN=... \
WECOMCS_ENCODING_AES_KEY=... \
PYTHONPATH=/path/to/LangBot/sdk/src \
uv run python tests/e2e/live_wecomcs_eba_probe.py \
  --path /wecomcs/callback \
  --log data/temp/wecomcs_eba_live_probe.jsonl
```

此探针仅用于诊断。最终 EBA 验收仍需独立 SDK Runtime 加 `EBAEventProbe` 插件路径。

## 独立 Runtime 插件端到端测试记录

2026 年 5 月 27 日，针对 `dev.rockchin.top` 及微信客户侧 UI 入口
`微信 -> 客服消息 -> 浪波智能客服` 完成部分插件端到端测试。

证据：

- 服务器 JSONL：`/home/wgc/LangBotxg/LangBotEbaTest/data/temp/wecomcs_eba_plugin_probe.jsonl`
- 触发文本：`EBA wecomcs dedupe probe 2026-05-27`
- `bot_uuid`：`cc810d2c-91f3-4f92-8f27-e1bf9f7b6cb4`
- `adapter_name`：`wecomcs-omni`
- 观测到的通用事件：`MessageReceived`、`event.type=message.received`
- 观测到的消息链：`Source + Plain`
- 观测到的聊天：`chat_type=private`、`chat_id=external_userid|open_kfid`
- 观测到的发送者：包含客服查询所得昵称/头像的客户 `User`
- 插件 API 探针：`send_message`、`get_message`、`get_user_info`、`get_friend_list`、
  插件/Workspace 存储、Manifest/列表 API 均成功
- 组件遍历：出站 `Plain` 和 `Image` 成功；`Face` 和 `File` 返回明确的 `NotSupportedError`；
  后续引用/转发回退发送因企业微信 `95001 send msg count limit` 阻塞

所用命令形式：

```bash
cd LangBot/sdk
uv run python -m langbot_plugin.cli.__init__ rt --debug-only --ws-control-port 5400 --ws-debug-port 5401 --skip-deps-check

cd LangBot
PYTHONPATH=/absolute/path/to/LangBot/sdk/src uv run main.py --standalone-runtime

cd data/plugins/LangBot__EBAEventProbe
DEBUG_RUNTIME_WS_URL=ws://127.0.0.1:5401/plugin/ws \
EBA_PROBE_LOG=/absolute/path/to/LangBot/data/temp/wecomcs_eba_plugin_probe.jsonl \
EBA_PROBE_API=1 \
EBA_PROBE_COMPONENT_SWEEP=1 \
EBA_PROBE_PLATFORM_API=1 \
uv --project /absolute/path/to/LangBot/sdk run python -m langbot_plugin.cli.__init__ run
```

所需真实 UI 触发：通过企业微信/微信客户侧 UI 向已配置的 `dev.rockchin.top` 客服账户发送客服消息。

## 当前验收

当前状态为 **EBA 部分验收**。

阻塞或待处理项：

- 此次运行未从真实微信客户 UI 发送入站媒体（`Image`、`Voice`、`File`），故接收侧媒体仍仅由单元测试覆盖。
- 流水线自动回复到达 `kf/send_msg`，但插件出站文本/图片成功发送后，
  测试账户触及企业微信 `95001 send msg count limit`。
  此项记录为账户/平台限流阻塞，而非转换或 API 形状失败。
- 当前 `EBAEventProbe` 运行未调用适配器专属的 `call_platform_api` 操作
  （`check_access_token`、`refresh_access_token`、`get_customer_info`）；平台 API 映射仍由单元测试覆盖。
- 入站语音/文件取决于真实客服回调及 `sync_msg` 端点是否以本地 SDK 建模的形状返回这些字段。
- 群组、成员、编辑、删除、管理及独立文件 URL API 均有意不声明，
  因为此客服协议路径不提供经过测试的通用对应项。
