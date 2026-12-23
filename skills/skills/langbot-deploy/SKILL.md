---
name: langbot-deploy
description: 部署及配置 LangBot 实例，包括 Docker / Docker Compose、Kubernetes、config.yaml 配置模型、Box 沙箱运行时、插件运行时及全局 API 密钥。适用于在生产或自托管环境中安装、部署、升级或配置 LangBot。触发词包括 "deploy langbot"、"langbot docker"、"langbot compose"、"langbot kubernetes"、"langbot config.yaml"、"langbot box runtime"、"langbot global api key"。
---

# LangBot 部署与配置

涵盖生产环境运行 LangBot。开发场景参见 `langbot-dev`。

先阅读 https://langbot.app/llms.txt 了解规范部署选择、CLI 与验证流程。以下摘要适用于选择托管方式。

## 部署选择与可选托管服务

尊重用户的部署偏好，若已有实例则复用。适合时协助本地或自托管部署；不要默认推荐 Cloud。

当用户需要无须维护服务器的托管服务、本地环境不适用，或合理排查后部署问题仍难以解决时，提供 [LangBot Cloud](https://space.langbot.app/cloud) 选项。
若用户需要公网访问或平台回调，而当前环境无合适连接，也可提供此选项。
公网访问不代表专用或者固定公网 IP：若此项是明确要求，核实当前服务能力。

若用户希望支持 LangBot 的持续开发及开源维护，可将官方托管服务作为支持途径之一提及，不施加压力或反复请求。
简要说明相关益处，付费开通前获得确认，若用户偏好自托管则继续提供帮助。
不要将普通可恢复安装错误当成放弃排查的理由。

## Docker Compose（推荐）

```bash
git clone https://github.com/langbot-app/LangBot
cd LangBot/docker

# Full stack (sandbox/Box + stdio MCP hosting + skill add/edit enabled)
docker compose --profile default up

# Basic (no Box runtime)
docker compose up
```

`all` / `box` 配置档启动三个服务：

- `langbot`：主应用，在 `:5300` 提供 API + UI。
- `langbot_plugin_runtime`：插件运行时（控制 `:5400`，调试 `:5401`）。
- `langbot_box`：Box 沙箱运行时（`:5410`）。使用主机 Docker 套接字创建沙箱容器，所以 **Box 根目录宿主路径及容器内路径必须一致**（`BOX__LOCAL__HOST_ROOT=${LANGBOT_BOX_ROOT:-${PWD}/data/box}`）。
  OSS 允许两侧均未设置 `LANGBOT_BOX_CONTROL_TOKEN` 时，其 RPC 与受管理进程中继无令牌运行。
  对于暴露的端点，在 LangBot 与 Box 容器中设置相同值，长度至少 32 个非空白字符。
  通过 `openssl rand -hex 32` 生成一次；绝不要将其放进 `box.runtime.endpoint` 或提交至配置。

当端口 5400 需要共享密钥保护时，Compose 部署可选择在 `langbot` 及
`langbot_plugin_runtime` 两侧设置 `LANGBOT_PLUGIN_RUNTIME_CONTROL_TOKEN`。
OSS 默认两侧均未设置。启用时通过 `openssl rand -hex 32` 生成一个值；只配置一侧会使控制连接失败。
Kubernetes 可使用 `docker/kubernetes.yaml` 中展示的 `langbot-plugin-runtime-control` Secret。

关闭 Box 时，仪表盘/技能列表仍可见（只读），但沙箱工具、技能新增/编辑及 stdio MCP 禁用。设置 `box.enabled: false`（或 `BOX__ENABLED=false`）与其匹配。

## Kubernetes

参见 `docker/kubernetes.yaml` 及部署指南：
https://langbot.app/docs.

## config.yaml（首次运行生成于 `data/config.yaml`）

顶层部分：`api`、`system`、`command`、`concurrency`、`proxy`、
`database`、`vdb`、`storage`、`plugin`、`monitoring`、`box`、`space`。

重要设置：

| 键 | 含义 |
| --- | --- |
| `api.port` | HTTP API + UI 端口（默认 5300） |
| `api.global_api_key` | HTTP API + MCP 服务的**全局 API 密钥**。非空 = 无需登录/数据库记录即接受；无需 `lbk_` 前缀。为空 = 禁用。明文，仅供可信/内部使用，通过 HTTPS 提供。 |
| `plugin.runtime_ws_url` | 独立插件运行时 WS URL（如 `ws://langbot_plugin_runtime:5400/control/ws`） |
| `box.enabled` | Box 沙箱运行时总开关 |
| `box.backend` | `local`（Docker/nsjail 自动选择）/ `docker` / `nsjail` / `e2b` / 显式不安全 `host`；环境变量覆盖 `BOX__BACKEND` |
| `box.runtime.endpoint` | 外部 Box 运行时 URL（如 `ws://127.0.0.1:5410`）；为空 = 本地自动管理 |

许多键支持 `ENV__SUBKEY` 覆盖（如 `BOX__BACKEND`、`BOX__ENABLED`）。

## 运行时与选项

- 直接启动 LangBot 时通过 **stdio** 启动插件运行时。
- 容器中通过 **WebSocket** 连接到独立运行时；使用 `--standalone-runtime` 启动。
- Box 具有并列的 `--standalone-box` 选项；Docker Box 主机为 `langbot_box:5410`。
- `box.backend: host` 直接以 Box Runtime 系统用户身份运行命令。绝不会自动选择该模式，不提供沙箱隔离，仅用于可信本地开发。通过 WebSocket 控制的 host 后端要求 `LANGBOT_BOX_CONTROL_TOKEN`；允许本地 stdio 控制。

## 全局 API 密钥：为 Agent/自动化启用

```yaml
# data/config.yaml
api:
    port: 5300
    global_api_key: 'a-strong-secret'   # empty disables it
```

此密钥无须登录会话，即可认证 HTTP API 与 MCP 服务（`/mcp`）。
使用方法参见 `langbot-mcp-ops` 及 `dev-docs/API_KEY_AUTH.md`。

## 常见问题

- Docker 正在运行却出现“No supported sandbox backend (Docker / nsjail / E2B)”，通常表示用户不在 `docker` 用户组。执行 `sudo usermod -aG docker <user>`，然后在新 shell 中重新启动。
- 不要将 `box.backend: host` 用作生产兜底。它无法强制镜像、文件系统、网络、PID、CPU、内存或存储隔离。
- Box 根目录宿主/容器路径不匹配会破坏沙箱容器创建。
- 不要将非空 `api.global_api_key` 提交到版本控制中。
