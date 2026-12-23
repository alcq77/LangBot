# 认证插件归档

`langbot_plugin.certification` 提供可选的归档认证格式，**仅用于 Cloud 跨租户共享同一 Worker 及同一插件/组件单例**。它不改变 `lbp build` 的输出：未签名的 `.lbpkg` 归档保持空 ZIP 注释，验证结果为 `absent`；Cloud 将其安装在专用 Worker 上。不存在专用证书或中间信任级别。

## Manifest 运行时配置

插件 manifest 仅可通过如下方式选择加入已认证的共享运行时配置：

```yaml
execution:
  python:
    path: main.py
    attr: Plugin
  sharedRuntime: shared-runtime-v1
  componentModel: stateless-v1
```

如果缺少 `execution.sharedRuntime`，manifest 仍为专用运行时 manifest。`shared-runtime-v1` 要求 `componentModel: stateless-v1`；这是对[无状态单例组件契约](stateless-components.md)的声明。传统的每安装对象行为在专用 Worker 上仍兼容，但不能获得认证。

## 信封格式

信封为 ZIP 注释内紧凑、排序后的 UTF-8 JSON。新无状态证书使用 `certified-plugin-envelope-v2`，且恰好包含以下字段。旧 v1 信封仍可读取和验证，但没有已签名的 `component_model`，不能授权共享单例部署。

```json
{
  "schema": "certified-plugin-envelope-v2",
  "key_id": "issuer-key-id",
  "plugin_id": {"author": "publisher", "name": "plugin"},
  "version": "1.2.3",
  "digest": "lowercase-sha256-hex",
  "shared_runtime": "shared-runtime-v1",
  "component_model": "stateless-v1",
  "signature": "base64-signature"
}
```

新 v2 信封要求 `shared_runtime: shared-runtime-v1` 和 `component_model: stateless-v1`。
专用运行时 manifest 必须保持未签名；含空声明的历史 v2 信封无法验证为认证。
较早的 v1 模式可以携带空声明，但不能授予 Cloud 共享权限，也不能视为未签名。
摘要是仅移除 ZIP 注释后的原始 ZIP 字节的 SHA-256，因此新增或替换信封不会改变签名摘要。
ZIP 注释限 16 KiB；归档 manifest 不解包直接读取，大小限 1 MiB。

## 签名与验证

该模块与算法无关，不增加密码学依赖。由拥有签发者密钥的部署提供签名回调和可信密钥解析器。Cloud 签发者使用 Ed25519。
OSS 不内置签发者公钥，仅支持一个 Workspace，并且不支持配置认证密钥或共享认证执行。请勿把仅供测试的 HMAC 模式用作信任边界。

```python
from langbot_plugin.certification import create_envelope, verify_archive, write_envelope

# signer(payload: bytes) -> bytes signs with the issuer's private key.
envelope = create_envelope(archive_bytes, "issuer-key-id", signer)
certified_archive = write_envelope(archive_bytes, envelope)

# key_resolver(key_id) -> verifier | None, where verifier(payload, signature) -> bool.
result = verify_archive(certified_archive, key_resolver)
if result.status != "valid":
    raise ValueError(result.status)
```

验证将信封的 `plugin_id.author`、`plugin_id.name`、`version`、规范化摘要、`shared_runtime` 及 `component_model` 与 `manifest.yaml` 绑定。
旧 v1 签名仍可通过密码学验证，但由于缺少已签名的 `stateless-v1` 声明，绝不会授予单例共享权限。
畸形或不受信任的签名并非未签名归档，Cloud 必须拒绝。
仅验证不等同于部署：须比较下载的确切制品、公开版本记录及已部署 Core 信任密钥环。
已审核的源码候选、`issued` 徽标或共享的代码/依赖树均不能证明真实的共享 Worker 正在运行。

## 验证状态

- `absent`：没有 ZIP 注释；传统归档。
- `valid`：信封、签名、摘要及 manifest 绑定均匹配。
- `malformed`：无效 ZIP 注释或畸形信封。
- `unknown_key`：已配置的解析器不信任 `key_id`。
- `signature_invalid`：可信密钥拒绝信封签名。
- `digest_mismatch`：ZIP 注释外的归档字节发生变化。
- `manifest_mismatch`：已签名标识或运行时配置与 `manifest.yaml` 不同。
- `unsupported_schema`：格式正确的信封使用了不支持的模式。
