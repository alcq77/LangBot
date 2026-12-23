# 认证插件

## 准入边界

Core 在制品存储、`PluginSetting` 持久化或 Plugin Runtime apply 请求**之前**验证插件归档。
它调用 SDK 公开 `langbot_plugin.certification.verify_archive()` API，从 ZIP 注释读取严格的证书信封，并在不提取载荷的情况下验证已签名规范化 ZIP 摘要。

Core 在持久化插件记录 `install_info._certification` 中保留制品 SHA-256、规范化摘要
（`normalized_zip_digest()`）、验证状态、声明的共享运行时配置档、`stateless-v1` 组件模型、密钥 ID、选定准入配置档及稳定准入代码。
该记录归属安装行；这项新增 JSON 元数据无须模式迁移。

## 可信签发者配置

托管 Cloud 通过带外方式预置非机密 Ed25519 签发者公钥环。
密钥 ID 必须匹配 SDK 信封；值为 base64 公钥，绝非私有签名密钥。
配置无效时按失败即关闭原则处理；只要其已签名归档仍安装，就在轮换期间保留旧签发者密钥。

```yaml
plugin:
  certification:
    trusted_public_keys:
      issuer-2026-q3: "<base64 encoded 32-byte Ed25519 public key>"
```

密钥 ID 必须匹配 SDK 信封。值为标准 base64 原始公钥，而非私钥或签名密钥。
无效密钥环配置会被拒绝，而非弱化验证。轮换期间保留活跃签发者密钥，直到由已退役 ID 签名的归档不再安装。

密钥环也可通过带外方式提供，托管部署即采用此方式：

```bash
PLUGIN__CERTIFICATION__TRUSTED_PUBLIC_KEYS_JSON='{"ed25519:issuer":"<base64>"}'
```

**空**密钥环为受支持状态，并非错误配置。OSS 默认采用该状态并支持一个 Workspace；在 OSS 配置认证密钥不是启用跨租户共享的受支持方式。
Cloud 预置密钥环，仅授予符合条件 v2 制品共享部署。
认证意味着符合 Cloud 跨租户使用同一 Worker 及同一插件/组件单例的资格，绝非专用证书或中间信任等级。

## 准入矩阵

| 部署 | SDK 验证 | 显式 `administrator_force` | 结果 |
| --- | --- | --- | --- |
| Cloud | 声明 `shared-runtime-v1` + `stateless-v1` 的有效信封 | 任意 | 准入共享单例配置档 |
| Cloud | 无签名 | 任意 | 安装至专用 worker，不具备共享资格 |
| Cloud | 畸形、不可信、无效或非共享声明 | 任意 | 存储前以 `CERTIFIED_PLUGIN_CLOUD_CERTIFICATE_INVALID` 拒绝；不将损坏签名视为未签名 |
| OSS | 无旧版信封 | 任意 | 准入专用配置档 |
| OSS | 声明 `shared-runtime-v1` + `stateless-v1` 的有效信封 | 任意 | 仅专用；OSS 无跨租户共享部署 |
| OSS | 引用**本实例可解析密钥**的无效声明 | false | 以 `CERTIFIED_PLUGIN_OSS_FORCE_REQUIRED` 拒绝 |
| OSS | 引用**本实例可解析密钥**的无效声明 | true | 准入专用配置档 |
| OSS | 本实例**无法解析**的声明（空密钥环） | 任意 | 准入专用配置档 |

不存在专用认证、专用签名或中间认证信任等级。咨询审核为内部先决条件，而非安装信任状态。
仅凭市场 `issued` 徽标、源码候选、匹配版本或共享制品/依赖树不能证明 Cloud 准入或 Worker 共享。
将下载归档 ZIP 注释、规范化摘要及已签名声明与公开版本记录及已部署 Core 可信密钥环比较。
在声称真实跨租户共享前，确认两个 Workspace 绑定共享一个 Worker PID、一个插件对象及每个声明组件的一个对象。

仅当 `key_id` 存在于已配置环中时，声明才“可解析”。
可解析密钥的可解析声明在签名、摘要、标识、配置档或组件模型验证失败时，OSS 中要求 `administrator_force`。
没有已解析证书标识的畸形或不支持信封视为不可信，并保持专用。

`administrator_force` 刻意严格：仅在安装请求携带布尔值 `true` 时识别。
本地上传端点接受 multipart 字段 `administrator_force=true`；GitHub 及 Marketplace 安装载荷携带相同字段。
现有资源管理授权边界保护这些端点。强制绝不会创建 Cloud 专用兜底或认证无效签名。
旧 v1 证书可能通过密码学验证，但因缺少已签名无状态组件声明，在 Cloud 中被拒绝；仅旧市场 `issued` 徽标不授予部署资格。
未签名 Cloud 归档是专用兜底。

## 运行时及日志

首个兼容无状态的 SDK 版本将携带 v2 证书及单例组件契约；最终版本号仅在发布时确定。
Core 必须在发送或选择新契约前固定该版本。
Core 仅在持久化认证记录表明验证有效、证书及准入配置档均为 `shared-runtime-v1`、准入代码具备共享资格、且记录制品 SHA-256 与安装行完全匹配时，选择 `shared-runtime-v1`。
缺失、畸形、过期、无效或专用准入事实选择 `dedicated`。安装、升级、配置修订、重启及重连均使用同一持久事实推导。

证书还必须绑定 `component_model=stateless-v1`。
该配置档为每个摘要 Worker 创建一个 `BasePlugin` 及每种组件的一个实例。
安装槽位仅包含不可变配置快照及授权；任务局部调用上下文选择活跃槽位。
未绑定组件模型的旧证书不具备共享部署资格。对应源码包在 OSS 策略下保持与专用 Worker 兼容。

现有公开插件日志边界在请求日志前，已通过
`RuntimeConnectionHandler.installation_scope()` 应用不可变安装绑定（包含 workspace UUID）。
这是真正的租户暴露边界，因此有效共享证书使用该绑定范围传输；Core 不另行创造日志流或暴露进程级日志输出。
专用及无效/旧安装使用相同现有安装范围。

## SDK 版本管理

按依赖顺序交付：SDK v2 证书支持，其次 Core 精确版本固定及锁文件，再到 Space 签名，最后 Runtime/Core 推出。
旧 v1 信封仍可验证，但不携带 `stateless-v1`，因此未经重新审核及 v2 重新签名绝不会选择共享单例部署。
