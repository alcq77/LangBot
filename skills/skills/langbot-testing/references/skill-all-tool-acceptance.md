# 验收矩阵 — Skill 全工具模型

将 LangBot Skill 统一为**已授权工具**的分支（`feat/agent-runner-plugin`）的验收标准。
Skill 不再受 `skill_authoring` 能力限制；`activate` / `register_skill` / 原生 `exec`
像原生工具一样暴露，仅受 **sandbox + skill_mgr** 限制。
发现由工具驱动（`langbot_list_assets` 为外部测试工具增加 `skills` 资产类别）。
Host 将已激活 Skill 持久化到 `host.activated_skills`（最后写入者获胜），
预填 `ToolResource.parameters`，使 runner 跳过逐工具 `get_tool_detail`。

## 变更内容（受测范围）

| 层 | 变更 |
| --- | --- |
| host | `toolmgr.get_all_tools` 移除 `include_skill_authoring`；`SkillToolLoader` 自身检查 sandbox+skill_mgr |
| host | `preproc` 移除 `include_skill_authoring` 分支；绑定 Skill + skills 资源受 `skill_mgr` 限制 |
| host | `resource_builder` 不再通过 `skill_authoring` 限制 Skill；通过 `tool_mgr.get_tool_schema` 填充 `ToolResource.parameters` |
| host | `persist_activated_skill` 写入 `host.activated_skills`（会话作用域） |
| sdk | `ToolResource.parameters`（完整 JSON schema）；`langbot_list_assets` 的 `skills` 资产类别 |
| local-agent | `build_llm_tools` 优先使用 `ctx.resources.tools.parameters`，回退至 `get_tool_detail`；`DEFAULT_MAX_TOOL_ITERATIONS` 20→100 |

## 维度

- **Runner**：`local-agent`（进程内逻辑、直接 Run API、`use_funcs` 中的 Skill 工具） ·
  `acp-agent-runner`（外部测试工具，通过 ACP 的 remote-ssh claude-code，MCP 网关使用 **HTTP 代理**） ·
  `claude-code-agent`（外部测试工具，claude-code CLI，MCP 网关使用 **stdio 桥接**，流水线 `28fd37ac`，remote-ssh→101）。

### Runner 传输差异（两者在 remote-ssh 上均开箱即用）

两个外部 runner 接收相同的 Host 生成网关 `AgentMCPServerConfig`，但注入方式不同，
且**两者均能自动实现远程访问；在 remote-ssh 上均无需 `public-url`**：

- **claude-code-agent → stdio 桥接。** MCP 配置通过 SSH stdin 以 base64 送至远程主机，
  由 `--mcp-config` 消费；网关条目为 `command/args`（stdio）MCP 服务器，
  其进程通过 SSH stdio 管道隧道返回主机。
- **acp-agent-runner → HTTP 代理 + SSH 反向隧道。** 网关是经 ACP `session/new {mcpServers}` 传递的 localhost HTTP MCP 代理。
  在无 `public-url` 的 `remote-ssh` 上，SDK 的 `AgentRunMCPAccess`
  （`mcp_access.py` 的 `_remote_reverse_tunnel`：location==remote-ssh 且 public_url 为空）
  发出 `ssh -R 127.0.0.1:<port>:127.0.0.1:<port>` 反向隧道，
  由 acp `default.py:521`（`ssh_args.extend(access.reverse_tunnel.ssh_args())`）消费，
  并将 `server_config.public_url` 指向主机本地 `http_mcp_endpoint`。
  远程 claude 访问 `127.0.0.1:<port>`，由隧道返回主机桥接。
  **`langbot-assets-gateway-public-url` 是无法使用反向隧道的拓扑的可选替代方案，而非要求。**

这是 **runner 插件传输细节，而非 Host 全工具分支问题**；
**两种** runner 均在未修改分支上端到端发现 Skill，证明这一点（见下方用例）。

> **更正（2026-06-22）。** 此文档较早修订版依据返回 `PROBEDONE 0 0` / 超时的一次运行，
> 声称 acp 在 remote-ssh 上「阻塞」且*必须*使用 `langbot-assets-gateway-public-url`。
> 那是**环境因素，而非 acp 缺陷**：重复后端实例（第二个检出版本 `LangBot-master/`，
> 其 Box Runtime 争用相同 `--ws-control-port 5410`），加上卡死的 Plugin Runtime
> （Host `emit_event` / `list_runners` 操作调用以 `ActionCallTimeoutError` 超时）。
> 在干净单实例 Runtime 重跑，**acp 无需 `public-url` 即通过反向隧道测试**
> （`PROBEDONE 1 17`，8–24 秒）。
- **生命周期**：发现 → 激活 → 操作（在激活挂载路径下执行原生 exec）→ 注册。
- **后端**：docker · nsjail · e2b。

## 用例及状态

| 用例 | 断言 | Runner | 状态 |
| --- | --- | --- | --- |
| `skill-tool-exposure-no-capability` | 为**没有** `skill_authoring` 的工具调用 runner 提供 Skill 工具；仅受 sandbox+skill_mgr 限制 | local-agent | **已覆盖（单元测试）** — `test_tool_manager_native.py`、`test_preproc.py` |
| `skill-activation-persistence` | 已激活 Skill 在同一会话新运行中保留（`host.activated_skills` 恢复） | local-agent | **已覆盖（单元测试）** — `test_skill_tools.py` |
| `toolresource-parameters-prefill` | runner 根据 `ctx.resources.tools.parameters` 构建 LLM 工具，无逐工具 `get_tool_detail` | local-agent | **已覆盖（单元测试）** — `test_run_assembly.py::test_build_llm_tools_uses_prefilled_schema_without_fetch` |
| `regression-existing-runner-behavior` | 已有 local-agent 用例（基础/rag/工具调用/引导/多模态）不变 | local-agent | **已覆盖（单元测试）** — 全量 host/sdk/local-agent 套件均通过，0 个新增失败 |
| `sandbox-skill-authoring-e2e` | 创建 → 注册 → 激活 → 从激活路径执行 → `E2E_OK` | local-agent | **通过（nsjail + docker）** — 通过 local-agent Debug Chat（流水线 `3e645b04`）完整链路通过：在 `/workspace` 创建+运行 → `exit 0` `SANDBOX_COMPLEX_SKILL_OK sum=10 product=24`；注册+激活；在 `/workspace/.skills/<name>` 中执行 `scripts/use.py`（读取 `data/input.json`）并写入 `activated_writeback.txt` → `exit 0`，两个标记均出现，文件写回 Host Skill 存储。先在 **nsjail** 上验证，然后在 #2271 修复（[langbot-plugin-sdk#87](https://github.com/langbot-app/langbot-plugin-sdk/pull/87)）后在 **docker** 上验证。 |
| `skill-discovery-via-mcp-gateway` | 外部测试工具调用 `langbot_list_assets(['skills'])` 并获得流水线可见 Skill | claude-code / acp | **通过（两者）** — 干净单实例 Runtime，remote-ssh→101。claude-code-agent（流水线 `28fd37ac`，stdio 桥接）：`PROBEDONE skills=1 tools=15`。acp-agent-runner（流水线 `b00794d2`，HTTP 代理 + SSH 反向隧道，**无 public-url**）：`PROBEDONE skills=1 tools=17`，8–24 秒。两者均证明全工具 `skills` 资产类别可被外部测试工具端到端发现。 |
| `skill-activation-cross-runner-parity` | local-agent 和外部工具均通过各自路径（`use_funcs` 对比 `langbot_call_tool`）访问 Skill | local-agent + claude-code + acp | **通过** — local-agent（use_funcs）✓、claude-code-agent（stdio 网关，`skills=1 tools=15`）✓、acp-agent-runner（经反向隧道的 HTTP 代理网关，`skills=1 tools=17`）✓ 均发现 Skill。 `skills` 数量匹配（1==1）；`tools` 数量（17 对 15）是 claude 自报计数，尚未与权威网关数量核对，最可能是模型计数差异，而非资产差异。 |

## 已知问题

- [#2271](https://github.com/langbot-app/LangBot/issues/2271) — docker 后端上缺少已激活 `/workspace/.skills/<name>` 的 `scripts/`/`data/`。
  已由 [langbot-plugin-sdk#87](https://github.com/langbot-app/langbot-plugin-sdk/pull/87)
  （`fix(box): recreate sandbox container when extra_mounts change`）**修复**，并 rebase 进入此分支。
  **更正后的根因：** 不是「docker 遮蔽了嵌套绑定挂载」（已证伪），实际缺陷为**容器复用**：
  `extra_mounts` 未参与 Box 会话兼容性检查，因此会话中途激活 Skill 时，docker 复用已运行容器，
  无法追加新绑定挂载，导致已激活 Skill 显示为空。
  修复将挂载签名记录在会话中，挂载集合改变时重建容器（幂等、无数据丢失）。
  为已有问题（Feat/sandbox #2072），在纯 `origin/master` + 内置 local-agent runner 上复现，
  故非本分支引入，而是本分支首次端到端暴露此路径。
  修复后 OPERATE 步骤在 docker 和 nsjail **均**通过（见退出标准 3）。
  合并需要发布新 SDK，并在 LangBot `pyproject.toml` 中提升 `langbot-plugin` 固定版本，
  才能进入正式发布的 LangBot。
- **nsjail + 过时 docker Workspace 制品（环境因素，非代码缺陷）。**
  若此前 docker 运行在 Workspace 下留下 root 所有目录（如 `data/box/default/.skills/`，
  因 docker 以 root 运行而创建为 root 所有），以调用用户运行的 nsjail 无法在 root 所有目录下创建嵌套 Skill 挂载目标，
  `runChild()` 因 `Launching child process failed` 失败，导致会话中的**每次** exec 都受影响
  （确切症状记录于 `box/service.py::build_skill_extra_mounts`）。
  修复：在运行 nsjail E2E 之前移除 root 所有的残留物
  （`sudo rm -rf data/box/default/.skills data/box/default/<stale-skill>`）。
  新 nsjail 运行创建用户所有制品，因此这是从 docker 切换后的单次清理。

## 退出标准

1. host/sdk/local-agent 的单元测试矩阵均通过，0 个新增失败。**（完成）**
2. `skill-tool-exposure-no-capability` + `skill-activation-persistence` + `toolresource-parameters-prefill` 已由单元测试覆盖。**（完成）**
3. `sandbox-skill-authoring-e2e` OPERATE 步骤在真实后端通过，证明端到端 Skill 使用。
   **（完成 — nsjail + docker）** — 完整创建→exec→注册→激活→从 `/workspace/.skills/<name>` 执行链返回 `exit 0`；
   已激活挂载运行 `scripts/use.py`（读取 `data/input.json` → `SANDBOX_COMPLEX_SKILL_OK sum=10 product=24`），
   并将 `activated_writeback.txt` 写回 Host Skill 存储。
   已在 nsjail 验证，然后在 #2271 修复（[langbot-plugin-sdk#87](https://github.com/langbot-app/langbot-plugin-sdk/pull/87)）后在 docker 验证。
4. `skill-discovery-via-mcp-gateway` 在外部测试工具上通过。
   **（完成 — claude-code-agent：skills=1 tools=15，24 秒）**
5. `skill-activation-cross-runner-parity` 在 acp 上通过。
   **（完成 — acp：skills=1 tools=17，8 秒，通过无需 public-url 的 SSH 反向隧道；干净单实例 Runtime）**

## 运行方法

- **单元测试**：LangBot `make test`；SDK `uv run pytest`；local-agent `uv run pytest tests/`。
- **浏览器端到端测试**：每条流水线的 Debug Chat；规范 Skill 提示词模式见
  [`sandbox-skill-authoring.md`](./sandbox-skill-authoring.md)。
  可自动化用例使用 `automation_*` 字段 + `scripts/e2e/pipeline-debug-chat.mjs`。
