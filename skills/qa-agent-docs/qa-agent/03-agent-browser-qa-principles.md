# Agent 浏览器质量保证原则

本文明确 LangBot Agent 测试的方向，避免项目演变成后端 API 冒烟测试框架。

## 主要目标

`langbot-skills` 应帮助 Agent 像使用产品的 QA 工程师一样工作，而非像后端 curl 脚本一样。

主要流程如下：

```text
developer intent -> lbs test plan -> agent controls browser -> UI result + console + logs -> report/assets
```

## 规则

1. 浏览器/界面交互是产品质量保证用例的事实依据。
2. 后端 API 或 curl 响应始终不足以将界面用例标记为通过。
3. 仅在尝试界面路径之后，或调试环境就绪情况时，允许将 API/curl/日志检查用于诊断。
4. 只有用户可见的界面结果正确，用例才算通过。
5. 可用时，Agent 应检查浏览器控制台和网络输出。
6. 如果支持截图或视觉能力，应检查空白页面、重叠、隐藏的操作、布局异常和错误提示。
7. 如果没有视觉模型，则使用 DOM/无障碍快照及控制台输出。
8. 新增稳定的界面路径应纳入 `cases/*.yaml`。
9. 新出现的重复故障模式应纳入 `troubleshooting/*.yaml`。
10. 绝不打印密钥、令牌、API 密钥或 localStorage 令牌值。

## 命令语义

`lbs` 管理资源并生成计划，不取代 Agent 的浏览器控制能力。

```bash
bin/lbs test plan pipeline-debug-chat
```

该命令会输出：

- 应使用的环境变量
- 所需技能
- 浏览器操作步骤
- 界面/控制台/视觉/日志检查
- 诊断选项
- 相关故障排查模式
- 报告模板

随后由当前 Agent 使用计算机使用能力、Playwright MCP 或其他可用的浏览器控制工具执行计划。

## 诊断

诊断可以包括：

- `bin/lbs env doctor`
- 浏览器控制台/网络检查
- 后端日志
- 有针对性的 API/curl 检查

诊断用来回答“在哪里失败？”，而不能替代“用户可见的界面是否正常工作？”。
