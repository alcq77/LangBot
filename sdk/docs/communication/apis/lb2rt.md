# LangBot 至 Plugin Runtime API 定义

## 连接与授权契约

控制传输在操作 RPC 开始前完成认证。最新通过认证的处理器立即取得所有权；旧处理器被隔离并关闭。

随后 LangBot 必须调用实例范围的 `set_runtime_config` 操作，不附带 `context` 信封：

```json
{
  "runtime_identity": {
    "instance_uuid": "instance-id",
    "runtime_id": "short-lived-runtime-id"
  },
  "worker_policy": {
    "max_cpus": 1.0,
    "max_memory_mb": 512,
    "max_pids": 128,
    "max_open_files": 256,
    "max_file_size_mb": 512,
    "require_hard_limits": true
  },
  "runtime_profile": "shared",
  "cloud_service_url": "https://space.langbot.app"
}
```

`runtime_identity` 与 `worker_policy` 在 Runtime 进程生命周期中保持冻结。重连允许重放完全相同的值，拒绝改变的值。

`get_debug_info` 与 `reconcile_plugin_installations` 同样为实例范围，不接受租户上下文。每个租户范围的 LangBot 到 Runtime 操作必须在请求数据旁（而非内部）携带以下完整上下文信封：

```json
{
  "instance_uuid": "instance-id",
  "workspace_uuid": "workspace-id",
  "placement_generation": 1,
  "installation_uuid": "installation-id",
  "runtime_revision": 1,
  "artifact_digest": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
}
```

`placement_generation` 是执行代次的兼容传输字段名。Runtime 拒绝缺失字段、跨实例操作、跨 Workspace 移动安装及过期代次或修订版转换。仅在较新修订版或代次中接受制品摘要变化。

### 运行时配置档与 worker 隔离

`shared` 配置档按完整安装绑定索引插件。代码经过摘要验证后按摘要只读共享，而每个安装拥有独立进程及可写的 `home`、`tmp` 和 `data` 目录。worker 注册使用绑定到同一元组的短时、一次性能力凭据。
当 `worker_policy.require_hard_limits` 为 true 时，若 nsjail 或委派的 cgroup v2 控制器不可用，配置失败。`oss_dev` 配置档为默认值，保留直接本地进程及制品 `.env` 加载。`shared` 拒绝旧版 `install_plugin`、`restart_plugin`、`delete_plugin` 及 `upgrade_plugin` 操作；共享生命周期变更仅使用 `apply_plugin_installation`、`remove_plugin_installation` 与 reconcile。

## `reconcile_plugin_installations`

此实例范围操作重放权威期望状态，不携带上下文信封。

### 请求

```json
{
  "installations": [
    {
      "binding": {
        "instance_uuid": "instance-id",
        "workspace_uuid": "workspace-id",
        "placement_generation": 1,
        "installation_uuid": "installation-id",
        "runtime_revision": 1,
        "artifact_digest": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
      },
      "enabled": true
    }
  ]
}
```

### 响应

```json
{
  "applied": ["installation-id"],
  "removed": [],
  "missing_artifacts": ["installation-id"],
  "failed_installations": [
    {
      "installation_uuid": "installation-id",
      "error_code": "dependency_prepare_failed",
      "message": "Plugin dependency installer exited with code 1"
    }
  ]
}
```

## `apply_plugin_installation`

此租户范围操作在上下文信封中携带安装绑定。若制品尚未缓存，需要先使用相同上下文通过 `file_chunk` 传输，再传入所得的不透明文件键。

### 请求

```json
{
  "artifact_file_key": "opaque-transfer-key.zip",
  "enabled": true
}
```

摘要已缓存时可以省略 `artifact_file_key`。

### 响应

```json
{
  "installation_uuid": "installation-id",
  "state": "starting",
  "artifact_path": "data/plugin-runtime/artifacts/sha256/0123.../code"
}
```

`state` 为 `starting`、`disabled`、`artifact_missing`、`failed` 或 `superseded`。`artifact_missing` 时省略制品路径。`superseded` 表示准备依赖期间，更新的并发期望状态转换隔离了此次应用操作。依赖准备失败返回稳定的 `error_code=dependency_prepare_failed` 及安全消息，不启动 worker。重新应用同一期望修订版将重试准备。

## `remove_plugin_installation`

此租户范围操作在上下文信封中携带完全匹配的当前绑定。过期移除请求被拒绝。

### 请求

```json
{}
```

### 响应

```json
{
  "installation_uuid": "installation-id",
  "state": "removed"
}
```

## `list_plugins`

### 请求

```json
{}
```

### 响应

```json
{
    "plugins": [
        {
            "id": "plugin_id",
            "name": "plugin_name",
            "version": "plugin_version"
        }
    ]
}
```

## `install_plugin`

### 请求

```json
```

### 响应

```json
```

## `emit_event`

### 请求

```json
{
    "event_context": {},
    "include_plugins": ["author/name"]
}
```

### 响应

```json
{
    "emitted_plugins": [],
    "response_sources": [
        {
            "kind": "reply_message_chain",
            "plugin": {
                "author": "plugin_author",
                "name": "plugin_name"
            }
        }
    ],
    "event_context": {}
}
```

`emitted_plugins` 包含其事件处理器已经运行的插件。`response_sources` 将事件上下文变更归因于实施该变更的插件：

- `reply_message_chain`：插件修改了事件上的延迟回复。
- `prevent_default`：插件启用了 `prevent_default`，即从流水线接管该消息。仅报告第一个设置此标记的插件。

消费方必须忽略未知 `kind` 值。

当 Host 在事件上下文设置 `origin_attribution: true` 时，事件处理器运行期间发起的插件级 `invoke_llm`、`invoke_llm_stream` 及 `send_message` 调用向其操作载荷添加 `origin_query_uuid`（事件的 `query_uuid`）。未设置标记的 Host 绝不会收到该字段，因此严格输入模式仍正常工作。LangBot 仅用于将监控记录归因于触发消息，绝不用于授权。处理器返回后发起的调用（如来自分离任务）不携带它。

## `list_tools`

### 请求

```json
```

### 响应

```json
```

## `call_tool`

### 请求

```json
```

### 响应

```json
```
