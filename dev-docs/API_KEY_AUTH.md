# API 密钥认证

LangBot 现在支持 API 密钥认证，使外部系统能够访问其 HTTP 服务 API。

## 管理 API 密钥

可以通过 Web 界面管理 API 密钥：

1. 登录 LangBot Web 界面。
2. 点击侧栏底部的「API 密钥」按钮。
3. 创建 API 密钥并立即复制其秘密。
4. 撤销不再需要的密钥。

由数据库支持的 API 密钥秘密仅返回一次。
LangBot 仅存储 SHA-256 查询哈希，因此日后无法显示或恢复已有秘密。
每把密钥归属一个 Workspace，具有显式权限作用域，并可设过期时间。
Workspace 由已认证密钥推导；`X-Workspace-Id` 请求头无法将其重定向至另一租户。

## 全局 API 密钥（config.yaml）

除了通过 Web UI 创建的密钥（存储在数据库中，前缀 `lbk_`），
LangBot 支持直接在 `data/config.yaml` 中定义的**全局 API 密钥**。
这是社区版面向自动化部署、基础设施即代码及 AI 智能体的引导选项，
用于**无登录会话且无需先创建数据库记录**的 API/MCP 访问。

```yaml
api:
    port: 5300
    # ...
    global_api_key: 'your-strong-secret-here'   # leave empty to disable
```

行为：

- 在社区版单例 Workspace 中，非空的 `api.global_api_key` 绑定至该 Workspace，
  并被 HTTP 服务 API 及 MCP 服务器接受。
- 多 Workspace SaaS 模式启用时拒绝全局配置密钥；
  SaaS 自动化必须使用数据库支持的 Workspace 密钥或闭源控制平面凭据。
- 全局密钥**不需要** `lbk_` 前缀；使用任意足够强的秘密。
- 留空（`''`，默认值）完全禁用；此时仅接受数据库支持的 `lbk_` 密钥。
- 添加密钥之前，已有安装不受影响：配置补全只回填顶层键，
  字段缺失时查询采用防御性处理。

> **安全：** 全局密钥以明文存储于 `config.yaml`，具有单例 Workspace 的完整固定权限集。
> 仅在可信/内部社区版部署启用，严格限制文件权限、始终通过 HTTPS 提供服务，若可能泄漏则轮换。

## 桌面账户会话

Desktop 会话为 Account 会话，而非 Workspace API 密钥。
在非 Cloud 实例中，启动器在数据根目录写入私有 `desktop-launcher.key`
（`data/`，或设置后的 `LANGBOT_DATA_ROOT`，lbctl 原生安装即以此方式运行；
0600，使用至少 32 随机字节生成的 URL 安全文本）。
Core 逐请求读取此文件，与 `X-LangBot-Launcher` 比较。
移除即禁用 Desktop；轮换在下一次请求生效。绝不将该请求头转发至 Space。

- 在 `/api/v1/user` 下，`space/authorize-url` 和 `space/bind-authorize-url`
  接受带启动器请求头的 `handoff=1`。绑定还需要 Account JWT。
  响应新增 `handoff: {id, secret, expires_in: 600}`；
  无有效启动器凭据时普通浏览器流程不变。
- 仅在系统浏览器打开 `authorize_url`。
  成功回调返回 `{handoff: "completed"}` 而非账户凭据。
  每 1.5 秒使用启动器请求头及 JSON `{id, secret}` 轮询 `POST space/handoff/poll`。
  `pending` 无结果；`completed` 包含 `result`，
  `failed` 包含 `error: {code, msg}`。
  终态结果只能读取一次；过期/未知凭据返回 404，过度轮询返回 429。
- `POST launcher-session` 同时需要启动器请求头及 Account Bearer JWT。
  返回 `{code, expires_in: 60}`（Desktop 不可用时 404，JWT 无效时 401）。
  窗口将 `{code}` POST 至 `launcher-session/redeem`，一次性接收 `{token, user}`。
  这转移原始会话，不续期或选择其他账户。无效或过期代码返回 404。

交接及窗口代码为进程局部状态，重启时过期。

## 使用 API 密钥

独立的 [`lbctl` CLI](https://github.com/langbot-app/langbot-cli)
使用这些 API 密钥，通过 Service API 管理运行中的 LangBot Workspace。
管理资源前可检查密钥的 Workspace 标识及服务器能力。
安装及命令参见 CLI 仓库。

### 认证请求头

使用以下任一方式在请求头中包含 API 密钥：

**方法 1：X-API-Key 请求头（推荐）**

```
X-API-Key: lbk_your_api_key_here
```

**方法 2：Authorization Bearer 令牌**

```
Authorization: Bearer lbk_your_api_key_here
```

## 可用 API

声明 API 密钥认证的端点接受用户令牌或 Workspace API 密钥。
密钥必须包含路由所需权限。
包括：

- **模型管理**：`/api/v1/provider/models/llm` 和 `/api/v1/provider/models/embedding`
- **机器人管理**：`/api/v1/platform/bots`
- **流水线管理**：`/api/v1/pipelines`
- **知识库**：`/api/v1/knowledge/*`
- **MCP 服务器**：`/api/v1/mcp/servers`
- 以及更多……

### 认证方式

每个端点接受**二者之一**：

1. **用户令牌**（通过 `Authorization: Bearer <user_jwt_token>`）：用于 Web UI 及已认证用户。
2. **API 密钥**（通过 `X-API-Key` 或 `Authorization: Bearer <api_key>`）：用于外部服务。

### 检查 API 密钥身份

`GET /api/v1/system/context` 验证 API 密钥（不接受用户 JWT），
无需资源权限即返回其绑定身份：

```json
{
  "code": 0,
  "msg": "ok",
  "data": {
    "instance_uuid": "...",
    "workspace_uuid": "...",
    "api_key_id": "...",
    "permissions": ["..."]
  }
}
```

## 示例：模型管理

### 列出全部 LLM 模型

```http
GET /api/v1/provider/models/llm
X-API-Key: lbk_your_api_key_here
```

响应：

```json
{
  "code": 0,
  "msg": "ok",
  "data": {
    "models": [
      {
        "uuid": "model-uuid",
        "name": "GPT-4",
        "description": "OpenAI GPT-4 model",
        "requester": "openai-chat-completions",
        "requester_config": {...},
        "abilities": ["chat", "vision"],
        "created_at": "2024-01-01T00:00:00",
        "updated_at": "2024-01-01T00:00:00"
      }
    ]
  }
}
```

### 创建新的 LLM 模型

```http
POST /api/v1/provider/models/llm
X-API-Key: lbk_your_api_key_here
Content-Type: application/json

{
  "name": "My Custom Model",
  "description": "Description of the model",
  "requester": "openai-chat-completions",
  "requester_config": {
    "model": "gpt-4",
    "args": {}
  },
  "api_keys": [
    {
      "name": "default",
      "keys": ["sk-..."]
    }
  ],
  "abilities": ["chat"],
  "extra_args": {}
}
```

### 更新 LLM 模型

```http
PUT /api/v1/provider/models/llm/{model_uuid}
X-API-Key: lbk_your_api_key_here
Content-Type: application/json

{
  "name": "Updated Model Name",
  "description": "Updated description",
  ...
}
```

### 删除 LLM 模型

```http
DELETE /api/v1/provider/models/llm/{model_uuid}
X-API-Key: lbk_your_api_key_here
```

## 示例：机器人管理

### 列出全部机器人

```http
GET /api/v1/platform/bots
X-API-Key: lbk_your_api_key_here
```

### 创建新机器人

```http
POST /api/v1/platform/bots
X-API-Key: lbk_your_api_key_here
Content-Type: application/json

{
  "name": "My Bot",
  "adapter": "telegram",
  "config": {...}
}
```

## 示例：流水线管理

### 列出全部流水线

```http
GET /api/v1/pipelines
X-API-Key: lbk_your_api_key_here
```

### 创建新流水线

```http
POST /api/v1/pipelines
X-API-Key: lbk_your_api_key_here
Content-Type: application/json

{
  "name": "My Pipeline",
  "config": {...}
}
```

## 错误响应

### 401 未认证

```json
{
  "code": -1,
  "msg": "No valid authentication provided (user token or API key required)"
}
```

或

```json
{
  "code": -1,
  "msg": "Invalid API key"
}
```

### 404 未找到

```json
{
  "code": -1,
  "msg": "Resource not found"
}
```

### 403 禁止访问

密钥对其 Workspace 有效，但不包含路由要求的固定权限。

### 500 内部服务器错误

```json
{
  "code": -2,
  "msg": "Error message details"
}
```

## 安全最佳实践

1. **保护 API 密钥**：安全存储，绝不提交至版本控制。
2. **使用 HTTPS**：生产环境始终使用 HTTPS 加密 API 密钥传输。
3. **定期轮换密钥**：定期创建新 API 密钥，撤销旧密钥。
4. **使用描述性名称**：为 API 密钥赋予有意义的名称，以跟踪用量。
5. **删除未使用密钥**：移除不再需要的 API 密钥。
6. **使用 X-API-Key 请求头**：为清晰起见，优先使用 `X-API-Key` 请求头。

## 示例：Python 客户端

```python
import requests

API_KEY = "lbk_your_api_key_here"
BASE_URL = "http://your-langbot-server:5300"

headers = {
    "X-API-Key": API_KEY,
    "Content-Type": "application/json"
}

# List all models
response = requests.get(f"{BASE_URL}/api/v1/provider/models/llm", headers=headers)
models = response.json()["data"]["models"]

print(f"Found {len(models)} models")
for model in models:
    print(f"- {model['name']}: {model['description']}")

# Create a new bot
bot_data = {
    "name": "My Telegram Bot",
    "adapter": "telegram",
    "config": {
        "token": "your-telegram-token"
    }
}

response = requests.post(
    f"{BASE_URL}/api/v1/platform/bots",
    headers=headers,
    json=bot_data
)

if response.status_code == 200:
    bot_uuid = response.json()["data"]["uuid"]
    print(f"Bot created with UUID: {bot_uuid}")
```

## 示例：cURL

```bash
# List all models
curl -X GET \
  -H "X-API-Key: lbk_your_api_key_here" \
  http://your-langbot-server:5300/api/v1/provider/models/llm

# Create a new pipeline
curl -X POST \
  -H "X-API-Key: lbk_your_api_key_here" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "My Pipeline",
    "config": {...}
  }' \
  http://your-langbot-server:5300/api/v1/pipelines

# Get bot logs
curl -X POST \
  -H "X-API-Key: lbk_your_api_key_here" \
  -H "Content-Type: application/json" \
  -d '{
    "from_index": -1,
    "max_count": 10
  }' \
  http://your-langbot-server:5300/api/v1/platform/bots/{bot_uuid}/logs
```

## 注意事项

- 支持 API 密钥的端点使用与 Web UI 相同的资源形状。
- 无需学习不同 API 路径，使用已有 API 文档与 API 密钥认证即可。
- API 密钥永不从请求头选择 Workspace，其持久化绑定具有权威性。

## Workspace 助手浏览器会话

`/api/v1/assistant` 下的 Workspace 助手端点是账户会话功能，
而非 API 密钥/MCP 自动化工具。
推荐及轮次需要 Workspace 作用域用户令牌和 `runtime.operate`。
会话读取同样强制执行账户所有权。

- `GET /recommended-model` 在面板打开时解析并验证推荐的支持工具模型。
  轮次中的显式 `model_uuid` 始终优先；不可用时绝不静默回退。
- `POST /conversations/{id}/turn/stream` 接受与 `/turn` 相同的修订、文本/模型或审批决定，并返回 NDJSON。
  `snapshot` 帧包含公开会话；`text` 帧包含当前模型调用的累计文本；
  `phase` 帧标识模型轮次或运行中的工具。
  快照替换临时文本/工具进度。`completed` 包含最终会话（含审批或失败状态）；
  `error` 为传输/准入故障。空行为心跳。
- `GET /conversations` 列出当前账户在此 Workspace 所有的最新 100 个会话。
  `GET /conversations/{id}` 在执行活跃时包含临时 `progress`（累计文本、轮次及运行中工具）。
- 断开流式响应仅脱离浏览器。
  后端拥有任务直至完成、批准、超时或显式停止。
  缓慢或缺失的使用方绝不阻塞执行；使用会话快照重新连接。
- `POST /conversations/{id}/stop` 为活跃轮次接受 `{ "revision": N }`。
  强制执行所有权及修订，取消执行并记录 `stopped`。
  停止不能回滚工具副作用，客户端不得自动重放写入。
  写入仍需确认已保存参数。
- 后台执行位于当前后端进程，最多四个同时轮次及原有 120 秒轮次限制。
  这不是持久任务队列：后端重启不会恢复中断任务。

原始 JSON `/turn` 端点仍与已有调用方兼容。

助手推荐使用 Space 的 `/api/v1/models/assistant/recommendation`，
它仅从助手池中选择具有新鲜成功健康检查的模型。
推荐不可用时返回 503，不回退至通用聊天排名。
浏览器在挂载助手前检查 Workspace 模型 Provider；
空 Provider 列表显示 Account 登录及模型设置操作，而非输入框。
