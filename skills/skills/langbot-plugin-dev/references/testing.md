# 在运行中的 LangBot 上测试插件

部署请使用 `langbot-deploy` 技能或 `docker/docker-compose.yaml`；设置实例（模型、流水线、机器人）请使用 `langbot-mcp-ops` 技能，而非直接使用 HTTP。

## WebSocket 测试

LangBot 的 WebUI 聊天使用 WebSocket。连接后测试消息流：

```
ws://<host>:<port>/api/v1/pipelines/<pipeline_uuid>/ws/connect?session_type=group
```

- `session_type=group` 用于模拟群聊
- `session_type=person` 用于私聊（始终触发流水线）

**需要 Origin 请求头** 才能通过 CORS：
```javascript
const ws = new WebSocket(url, {
  headers: { Origin: 'https://your-langbot-domain' }
});
```

发送消息：
```json
{"type": "message", "message": [{"type": "Plain", "text": "hello"}]}
```

接收：
- `{"type": "connected", ...}`：连接建立
- `{"type": "user_message", "data": {...}}`：已发送消息的回显
- `{"type": "response", "data": {"content": "...", "is_final": true/false}}`：机器人回复（流式）

## 群聊触发规则

真实机器人依据实际生效的 `message_policy.trigger` 决定群消息是否准入：

```json
{
  "group-respond-rules": {
    "at": true,          // Respond when @bot
    "prefix": ["ai"],    // Respond to messages starting with "ai"
    "random": 0.0,       // Probability of responding to any message (0.0-1.0)
    "regexp": []         // Regex patterns
  }
}
```

在隔离的测试机器人上，将机器人或路由策略中的 `random: 1.0` 设置为该值。聊天调试使用中性策略，无法测试群聊准入或回复格式。

`GroupMessageReceived` 在准入之前触发；`GroupNormalMessageReceived` 仅针对准入后的非命令消息触发。

## 插件热重载

**不支持热重载**。修改插件文件后：

```bash
docker restart <runtime-container>
# Wait ~5 seconds for plugin to re-mount
```

主 LangBot 容器不需要因插件修改而重启，只需重启运行时容器。

## 容器重启时机

修改插件文件后，**只需重启运行时容器**：

```bash
docker restart langbot-test-runtime
# Wait ~15 seconds before testing
```

**何时两者都要重启（先运行时，再主机）：**
- 新增或移除 Command 或 Tool 组件（主机缓存组件列表）
- 修改 `manifest.yaml` 结构

```bash
docker restart langbot-test-runtime
sleep 8
docker restart langbot-test
sleep 8
```

**⚠️ 不要同时重启两者**：主机可能在插件挂载之前建立连接，造成 502 错误或插件注册缺失。

## 测试 Webhook 组件

1. 安装插件，或通过 `lbp run` 连接插件，然后在 WebUI 中确认权限。此前，该 URL 返回 403，列表为空。
2. 从插件详情页、`lbctl plugin webhooks <author> <name>` 或 `GET /api/v1/plugins/<author>/<name>/webhooks` 获取 URL。
3. 使用 `curl` 调用它，并测试错误凭据。Webhook 名称属于路径的一部分；子路径作为 `request.path` 传入。

| 状态码 | 含义 |
| --- | --- |
| 403 | 插件已禁用或权限未确认 |
| 404 | 安装 ID 或 Webhook 名称错误；重新安装会改变 ID |
| 413 | 请求体超过 1 MiB |
| 429 | 超出每安装的速率限制或在途请求上限 |
| 502 | `handle()` 抛出异常或返回无效响应；查看插件日志 |
| 503 | 运行时正在重连或插件未运行 |
| 504 | `handle()` 超过 30 秒，已取消 |

如果组件缺失，检查其 YAML 是否含有 `spec` 键（`spec: {}` 即可）。`manifest.yaml` 中的配置默认值要等成员保存配置后才会存储，因此应将空令牌视为“拒绝”。

## 调试清单

插件无法正常运行时：

1. **检查运行时日志**：`docker logs <runtime-container>`，查找挂载或初始化错误
2. **检查主机日志**：`docker logs <langbot-container>`，查找流水线处理错误
3. **确认插件已加载**：`GET /api/v1/plugins` 应列出你的插件
4. **直接测试聊天**：调试聊天绕过机器人准入。如果在那里正常，则在机器人上重复测试。
5. **检查路由策略**：在真实机器人上查看群聊规则和命中路由的已启用插件列表。
6. **确认模型已配置**：聊天的 `config.ai.runner_config[config.ai.runner.id].model.primary` 必须指向有效模型 UUID，且 API 密钥可用。
