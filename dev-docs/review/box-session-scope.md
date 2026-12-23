# Box 会话范围

> 最近审核：2026-07-12
> 状态：已实现 Host 所有的散列执行范围；Runner/流水线会话模板已移除。
> 相关：[Box 架构](./box-architecture.md) | [Box 与 Plugin Runtime 对比](./box-vs-plugin-runtime.md)

## 1. 决策

LangBot Host 拥有事件运行使用的 Box 会话。流水线、Agent 或 Runner 无法选择全局、每用户、每会话或每查询沙箱模式。

`BoxService.resolve_box_session_id(query)` 始终返回如下形态：

```text
lb-box-<64 lowercase SHA-256 hex characters>
```

结果恰好为 71 个 ASCII 字符。
原始平台、用户、群组、会话、线程及事件标识绝不会出现在 Box 会话 ID 中。
这避免不安全路径字符、无界标识长度及通过运行时/容器元数据泄露标识。

此规则代替所有旧概念：

- 流水线或 Runner 的 `box-session-id-template` 字段；
- 全局强制会话模板；
- 允许调用方提供沙箱范围的 API 字段；
- LocalAgent 专属的 Host 注入 Box 可用性、范围或流水线 ID。

## 2. 规范 Host 范围

计算散列前，Host 按下列维度创建规范、已排序 JSON 范围：

| 维度 | 用途 |
| --- | --- |
| `instance_id` | 隔离不同 LangBot 安装 |
| `workspace_id` | 可用时保留 Workspace/租户边界 |
| `bot_id` | 防止两个机器人意外共享沙箱 |
| `platform_adapter` | 分离来自不同适配器的相同目标 ID |
| `target_type` / `target_id` | 标识平台会话或事件目标 |
| `thread_id` | 可用时隔离目标内部线程 |

Host 对规范 JSON 进行域分离并计算散列。Runner 输入、Runner 配置及工具参数不是此范围的可信来源。

### 2.1 目标标识优先顺序

Host 按如下顺序解析 `target_type` / `target_id`：

1. 对于由流水线支持的运行，使用准确 Query launcher 元组。
2. 对于纯 EBA 运行，使用 `delivery.reply_target.target_type/target_id`
   （接受 `launcher_type/launcher_id` 别名）。
3. 若无交付目标，使用 `conversation_id`。
4. 对于没有会话的非消息事件，使用 `event_id`，产生事件范围沙箱。

适配器类或声明的适配器能力提供平台适配器标识。
Host 在活跃 LangBot 实例、Workspace、机器人及线程维度存在时包含它们。

### 2.2 稳定性及隔离

相同规范化范围始终产生同一散列，因此同一平台会话中的重复运行复用同一 Box Workspace。
当显式平台回复目标保持相同时，轮换转录/会话 ID 不改变范围。

不同目标、线程、Workspace、机器人、平台适配器或 LangBot 实例改变散列。
如果交付目标不可用且回退至 `conversation_id`，不同会话也产生不同散列。
事件范围回退隔离无关非消息事件。

### 2.3 失败即关闭

若私有 Host 范围标记存在但为空或畸形，Box 以 `BoxValidationError` 拒绝执行。
直接 Query 既无有效 Host 范围也无 launcher/会话标识时，同样被拒绝。
不存在 `unknown`、原始 Query ID、全局或调用方选定的回退。

## 3. Host 执行 Query

Runner 回调需要 Host 所有的 Query 视图，因为模型/工具加载器已消费该类型。
Query 为内部对象，绝不作为 Runner 可控制对象暴露。

- 流水线运行将确切当前 Query 存于 `AgentRunSession`。
- 纯 EBA 运行构建最小 Query，具有有效 Session 及
  `pipeline_config=None`、`pipeline_uuid=None`。
- Host 附加规范 `_host_box_scope`，并将已授权技能名称放入 `_pipeline_bound_skills`。
- `PluginToRuntimeAction.CALL_TOOL` 从活跃 `run_id` 恢复此 Query，再分发至 `ToolManager`。

这样使流水线及纯 EBA 执行具有同一 Host 工具路径，而无需为独立 Agent 虚构流水线。

## 4. Runner 回调路径

Runner 实现可使用任一回调传输：

1. SDK/Python Runner 调用 `RunnerAPIProxy.call_tool`。
2. 外部 harness 调用 SDK 所有的范围限定 MCP bridge。

两种传输均发出同一 `PluginToRuntimeAction.CALL_TOOL`。
Host 随后验证相同运行授权、恢复相同执行 Query，并分发至相同 ToolManager 与 BoxService。

```text
Runner
  +-- RunnerAPIProxy.call_tool --------+
  |                                      |
  +-- SDK-owned scoped MCP bridge -------+--> PluginToRuntimeAction.CALL_TOOL
                                              --> run authorization
                                              --> execution Query
                                              --> ToolManager
                                              --> BoxService
                                              --> lb-box-<sha256>
```

Runner 无须使用 MCP。本地 Python Runner 可直接使用 SDK；代码 Agent harness 可使用 bridge。
传输不定义不同授权或沙箱语义。

## 5. 技能及挂载

同一 Host 范围的原生 exec 与技能支持的 exec 使用相同散列会话。
创建会话时，`BoxService.build_skill_extra_mounts(query)` 将可见、已授权技能包添加到 `/workspace/.skills/<name>` 下。

技能激活控制哪些技能支持的工具与路径可用。
不创建不同会话，亦不授予 Runner 更改会话 ID 的权限。

## 6. `mcp-shared` 是另一会话

LangBot 可将已配置 stdio MCP 服务作为 Box 内受管理进程托管。
这些长期运行的基础设施进程共享专用 `mcp-shared` 会话，并由 `process_id` 彼此隔离。

这与上文范围限定 MCP bridge 分离：

| 路径 | 用途 | 会话规则 |
| --- | --- | --- |
| Runner 范围限定 MCP bridge | 为一次活跃运行调用已授权 Host 工具 | Host 所有的 `lb-box-<sha256>`，来自运行执行 Query |
| MCP-in-Box stdio 服务 | 保持已配置 MCP 服务进程运行 | 专用持久 `mcp-shared` 会话 |

通过 Runner bridge 调用沙箱工具绝不会将运行 Workspace 重定向至 `mcp-shared`。
反过来，MCP 服务受管理进程生命周期不继承当前事件范围。

## 7. 配置与兼容性

流水线元数据、Runner 配置或公开流水线/Runner API 中没有 Box 会话范围字段。
运营人员配置 Box 子系统本身（`box.enabled`、后端/运行时设置、配置档、挂载允许名单、配额及 Workspace 根目录），而非每 Runner 会话模板。

含 `box-session-id-template` 的旧配置在 4.x 契约中不受支持。
LangBot 4.x 不迁移 LangBot 3.x 配置或数据库，因此移除的字段不作为兼容性回退读取。

## 8. 回归覆盖

发布测试应证明：

- 每个事件运行的会话 ID 匹配 `lb-box-[0-9a-f]{64}` 且不含原始标识；
- 相同规范 Host 范围稳定，不同目标、会话、线程、机器人、适配器、Workspace 或实例均隔离；
- 表示同一平台会话的流水线与纯 EBA 运行产生相同规范范围；
- 缺失 Host/Query 标识时按失败即关闭处理；
- SDK/Python `call_tool` 和范围限定 MCP bridge 均进入 `PluginToRuntimeAction.CALL_TOOL` 并恢复运行执行 Query；
- Runner 载荷/配置无法覆盖会话 ID；
- stdio MCP 进程留在 `mcp-shared` 中，并按进程 ID 隔离；
- 已授权技能挂载至散列运行会话，不创建每技能会话。
