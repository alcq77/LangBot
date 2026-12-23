---
name: langbot-space-ops
description: 通过 Space MCP 服务浏览及搜索 LangBot Space 市场（插件、MCP 服务、技能）。适用于 AI Agent 需要通过 MCP 在 space.langbot.app 发现 LangBot 扩展的场景。涵盖 /mcp 端点、个人访问令牌（PAT）认证、工具接口及客户端配置。触发词为 "langbot space mcp"、"search langbot plugins"、"langbot marketplace mcp"、"space.langbot.app mcp"。
---

# LangBot Space MCP 操作

LangBot Space（space.langbot.app）提供 **MCP 服务**，让面向用户的 AI Agent 浏览及搜索市场（插件、MCP 服务、技能），并为自动化配置对实时模型排序。

## 端点

```
https://space.langbot.app/mcp
```

传输：**可流式 HTTP**（无状态，JSON 响应）。对于自托管 Space 实例：`http://<host>:8383/mcp`。

## 认证

复用现有**个人访问令牌（PAT）**，与 `lbp` CLI 使用的令牌相同。
在 Space 账户中创建令牌（Profile → Personal Access Tokens），然后作为 Bearer 令牌发送：

```
Authorization: Bearer <your-pat>
```

未携带有效 PAT 的请求收到 `401 Unauthorized`。

## 客户端配置

```json
{
  "mcpServers": {
    "langbot-space": {
      "url": "https://space.langbot.app/mcp",
      "headers": { "Authorization": "Bearer <your-pat>" }
    }
  }
}
```

## 工具接口

| 工具 | 用途 |
| --- | --- |
| `list_plugins` / `search_plugins` / `get_plugin` | 插件市场 |
| `list_mcp_servers` / `search_mcp_servers` / `get_mcp_server` | MCP 服务市场 |
| `list_skills` / `search_skills` / `get_skill` | 技能市场 |
| `select_models` | 配置向导实时最优优先模型列表；可选 `category` 过滤 |

`list_*` 与 `search_*` 支持分页（`page`、`page_size`）。`get_*` 接收 `author` + `name`。
工具接口对应 `/api/v1/marketplace/*` 下的 REST 端点；`select_models` 对应 `/api/v1/models/selection`。
所有工具均为只读。

`select_models.category` 接受 `chat`、`embedding`、`rerank`、`tts` 或 `asr`。
TTS 条目包含 `model.default_voice`；创建 TTS 模型时将其作为 `extra_args.voice` 传入。
部分服务商要求带有模型限定的音色名称。

## 使用方法

1. 在 Space 账户设置中创建 PAT。
2. MCP 客户端使用 Bearer PAT 指向 `https://space.langbot.app/mcp`。
3. 使用 `search_plugins` / `search_mcp_servers` / `search_skills` 查找条目，再使用 `get_*` 获取详情（例如，获取作者/名称供 LangBot 自身安装使用）。
4. 对于自动本地 Agent 配置，调用 `select_models`（可选传入 `category`）并选择第一个兼容条目。
   排序先按最新探测状态（可用、未探测、不可用），再按 Space 推荐。每个条目包含 `availability.up`、`last_probed_at`、延迟及 HTTP 状态。

## Runner 用途推荐

Agent、流水线及配置向导推荐时，使用带 `runner_usage: "agent"` 的 `search_plugins`，事件处理器使用 `runner_usage: "event"`。
组件类型仍为 `Runner`。只接受这两个精确值；省略可选字段可保留无过滤浏览。

```json
{"query":"", "runner_usage":"agent", "page":1, "page_size":100}
```

插件结果包含 `latest_version` 及 `runner_usages: string[]`，后者是最新可安装版本中的显式用途并集。
仅在数组显式包含目标用途时推荐插件。缺失、空、畸形或未知用途绝不能表示 Agent 兼容。
仅支持事件的插件绝不能进入 Agent 推荐。旧版软件包等待修正发布期间，过滤结果为空是有效结果；绝不能移除过滤条件来填充推荐列表。

REST 调用方在 `POST /api/v1/marketplace/extensions/search` 与兼容端点 `POST /api/v1/marketplace/plugins/search` 均使用 `runner_usage`；回退时保留它。统一端点另加 `"type_filter":"plugin", "component_filter":"Runner"`。
用途与其他过滤条件执行 AND 后再分页并计算 `total`；MCP/Skill 条目不匹配。无效 REST 值返回 HTTP 400。

在网页中打开相同过滤条件：
`https://space.langbot.app/market?type=plugin&component=Runner&runner_usage=agent`
（或 `runner_usage=event`）。在 Runner 用途行切换 All / Agent / Event。

## 实现与维护（面向 Space 开发者）

- 服务：`internal/controller/mcp/server.go`（官方 Go MCP SDK
  `github.com/modelcontextprotocol/go-sdk`）。工具直接调用服务层
  （`PluginService`、`MCPService`、`SkillService`、`ModelStatusService`）。
- 挂载：`internal/controller/api.go` 中的 `/mcp` 和 `/mcp/*any`。
- 认证：通过 `AccountService.ValidatePersonalAccessToken` 进行 PAT 认证。
- 文档：`docs/MCP_SERVER.md`。

> 增加、删除或修改应可供 Agent 访问的市场 API 端点时，更新对应 MCP 工具**及**本技能。
> MCP 工具接口与 API 必须保持一致（见 `AGENTS.md`）。

## 常见问题

- PAT 前缀为 `lbpat_`（Space），与 LangBot 的 `lbk_` API 密钥不同。
- 此服务仅用于读取/浏览，不发布或修改市场条目。此类操作使用 Web UI 或 REST API（具有适当授权）。
