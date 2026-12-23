# 事件调试端到端回归 — 2026-09-05

环境：Windows、Vite :3000、Core :5300、独立 Plugin Runtime :5400/:5401、独立 Box :5410、Docker 后端。
测试使用 Edge 浏览器控件及隔离、未绑定的 Agent `E2E Debug 0905`（`49e52ae0-6a99-46ce-975e-70164b2786ec`）。
因 Edge 文件上传已禁用，本地插件维护使用经过认证的 localhost 管理 API。

## 覆盖清单

- 消息输入：空输入、纯文本、多轮上下文、流式期间编辑草稿。
- 结构化事件：群成员加入/离开/禁言、好友申请/添加、反馈、机器人状态、消息编辑/删除/反应、平台及自定义事件。
- 载荷验证：非法 JSON、非对象 JSON、Unicode 及嵌套字段。
- 执行跟踪：中间/最终文本、返回的思考、工具参数/结果、工具失败、无输出失败、无重复完成。
- 生命周期：保存并运行、Provider 故障与恢复、长输出/自动滚动、运行时切换 Agent、重新连接。
- 视觉检查：滚动区域约束、长工具 JSON、错误卡片、窄视口。

## 发现及修复

1. 合成调试 Query 缺少公开 Workspace 字段。原生工具在 Skill 挂载查找期间失败。
   将可信 ExecutionContext 字段映射至合成查询；修复后实际 Docker exec 返回 `E2E_TOOL_OK`。
2. LocalAgent 上下文组装缺少结构化事件数据。在当前输入前添加有界的 user 角色事件事实消息，
   保留普通空数据消息行为。安装修正后的本地插件后，浏览器群成员加入/离开/好友/反馈返回唯一 JSON 探针标记。
3. 可见输出前的模型故障留下空 Agent 卡片。隐藏无可见执行步骤的输出条目。
4. 已完成的消息请求清除了新编辑草稿。仅清除已提交的输入值；浏览器保留了 `NEXT_DRAFT_SHOULD_REMAIN`。
5. 即使 `result.ok=false`，工具传输完成也显示成功。将显式失败工具结果视为失败；实际 exec 退出码 7/stderr 得以保留。
6. 原生文件工具在选择远程 Box 执行前解析 Core 主机路径。
   对远程/无主机根目录的部署先选择 Box，验证虚拟路径边界，并覆盖全部五个文件工具。
7. 此本地旧版配置没有 `box.local.host_root`，导致 Docker 无可写 `/workspace` 挂载。
   添加显式本地开发根目录，并保持只读根文件系统启用。

8. 工具执行后，LocalAgent 在累计分块中重复此前轮次。对这些分块剥离已显示前缀；
   真实思考文本在 write/read 之间现只出现一次。
9. 未提供过滤器时，远程 grep 生成 Python `include = null`。将其序列化为 Python 字面量，
   并测试可选值/带引号值。

## 外部配置观察

LangBot Models 中的 `gpt-4.1-mini` 返回没有可用渠道；NewAPI rockchin 返回令牌无效。
跟踪记录报告了这些情况；测试使用可用的 `claude-opus-4-8` 和 `deepseek-v4-flash` 模型继续。
测试 Agent 现使用后者。未变更凭据。

## 结果

### 浏览器结果

通过 UI 执行全部 15 种预置事件类型和一种命名自定义事件。
这些覆盖合成调试事件分派，而非来自真实消息平台的投递。

| 事件 | 观测结果 |
| --- | --- |
| `message.received` | 纯文本标记、多轮工具执行及恢复成功。 |
| `message.edited`、`message.deleted`、`message.reaction` | 返回 `EDIT_10`、`DELETE_11`、`REACTION_12`。 |
| `group.member_joined`、`group.member_left`、`group.member_banned` | 返回 Unicode 成员数据/`JOIN_42`、`LEFT_7`、`BANNED_20`。 |
| `friend.request_received`、`friend.added` | 返回 `FRIEND_8`、`ADDED_19`。 |
| `bot.muted`、`bot.unmuted`、`bot.invited_to_group`、`bot.removed_from_group` | 返回 `MUTED_13`、`UNMUTED_16`、`INVITED_17`、`REMOVED_18`。 |
| `feedback.received` | 返回 `FEEDBACK_9` 及 JSON 中的数字评分。 |
| `platform.specific`、`custom.e2e_probe` | 读取嵌套 JSON，返回 `PLATFORM_14` 及自定义事件类型/`CUSTOM_15`。 |

- 空消息、格式错误 JSON 及非对象 JSON 未启动执行。
  覆盖了 Unicode、嵌套数组/对象以及空事件对象。空自定义事件名称验证未得到确证。
- 修复后实际 Docker `exec`、`write`、`read`、`edit`、`glob` 和 `grep` 均成功。
  文件限制在 `/workspace/e2e-debug-0905`。最终未带 `include` 的 grep 返回
  `probe.txt`、第 1 行、`E2E_EDIT_OK`，总数 1。
- 非零 exec 退出保留退出码 7/stderr 并显示失败。
  `sleep 3` 配合 `timeout_sec=1` 返回 `timed_out`、`ok=false`、约 1037 ms，
  并以实际超时消息显示失败。
- Provider 返回的思考、中间文本、工具参数/结果及最终文本按顺序出现。
  累计前缀修正后，重复的先前思考只出现一次。不返回思考的模型不应显示思考。
- 两个浏览器标签运行独立调试会话且未混合对话记录。
  `exec sleep 30` 显示运行中时，切换 Agent 清除旧对话记录/运行状态。
  返回并发起新请求产生 `AFTER_CANCEL_OK`。这验证 UI 取消/恢复；
  已经启动的容器命令终止时间未独立测量。
- Core 重启及独立 Plugin Runtime 重连成功恢复。开发服务仍运行。
- 在 1280 x 800 测试视口，最终对话记录测得高度 315、滚动高度 5203、距底部距离 0，
  客户区/滚动宽度均为 333：自动滚动和水平约束通过。已检查截图，之后重置视口覆盖。

### 自动化验证

- Core：编排器、执行上下文、调试控制器/服务、原生工具及 Skill 工具共 130 项通过、24 项跳过。
  跳过项为 Windows 不可用的 POSIX 安全主机文件系统用例，仍需 Linux 验证。
  两个能力分支均覆盖远程 Box 路由。
- LocalAgent 完整套件：使用 `PYTHONUTF8=1`，185 项通过。
- 前端跟踪 reducer：5 项通过；TypeScript `tsc --noEmit` 通过。
- 已更改 Python 实现/测试的 Ruff 检查及 Git 空白检查通过。已有 Pydantic 弃用警告仍存在。

隔离、未绑定的 Agent `E2E Debug 0905` 保留供复现。未发送真实平台消息。
此次运行不声称覆盖每个 Provider、模型回退策略、Linux 主机文件操作或实时平台适配器入口。

## 后续：模拟平台操作

原始运行未验证平台操作工具：合成信封没有支持的平台 API 或回复目标。这是覆盖缺口。
调试现提供模拟适配器能力及合成回复目标，同时保留工具选择、事件兼容性和参数验证。
事件目标仍由 Host 冻结。仅平台操作被模拟；原生工具仍正常执行。

在用户的 `localagent test` Agent（`0dc5d7d3-07b2-4c4c-bb2b-a4f8e40e3a76`）上经浏览器验证，
未改变其欢迎系统提示词：`group.member_joined` 导致真实 `event_reply` 工具调用，
带有 `text: Hello，Debug User`。
其模拟结果包含 `api: send_message`、`target_type: group`、`target_id: debug-group`、
`mock: true` 和 `delivery: simulated`。
UI 将此标记为模拟执行而非文本输出或真实投递，并在完成后显示工具数量。

模拟平台响应是确定性夹具，不是真实适配器支持或投递的证据。
读取操作返回合成信息；列表操作返回空夹具列表。
服务/平台工具回归：44 项通过，包括模拟回复、显式目标发送、身份/群组查询、请求拒绝、验证，
以及断言从未访问真实 bot manager。TypeScript 和 Ruff 检查通过。

同一次浏览器运行随后暴露了成功模拟结果后的重复 `event_reply` 调用，
以及一次使用意外 `_call` 参数的非法 `event_get_actor` 调用。
非法调用被拒绝并显示失败。通过切换 Agent 取消了运行。
因此这验证了模拟调用/结果路径，但不能证明该配置模型恰好完成一次欢迎工作流。
在此检查点尚未确定原因。

后续调查、更新的 SDK 形状 Mock 夹具（包括非空默认列表）、取消修正、完整事件矩阵、
Linux 验证及剩余的 Provider/流式压力限制，见[完整后续报告](./EVENT_DEBUG_FULL_QA_2026-09-05.md)。
其结果取代上面的检查点数量和夹具说明。
