# 沙箱条件兼容性测试夹具

`sandbox-scope-schema.json` 保留了 master 分支提交 `9b7ba0d64708496ace30a82866f6dbc185f089dc`（`templates/metadata/pipeline/ai.yaml`）中的沙箱字段，仅用作通用动态表单条件渲染器的回归测试输入。
它**不是**随产品发布的 Pipeline 元数据、已安装的插件清单，也不意味着 4.11 插件可以选择 Host 的执行沙箱作用域。

旧 local-agent 页面已停用。其单元测试矩阵（可用性优先级、去除首尾空白后的强制作用域、有序覆盖、语言版本一致性以及 live/external/system 解析）仍有测试覆盖。现在的浏览器覆盖会挂载真正的 `DynamicFormComponent`，并在不重新挂载的情况下更新调用方上下文，而非依赖已移除的 PipelineForm Box 轮询器或作用域值强制转换逻辑。另有一项使用真实 Pipeline 的浏览器回归测试，验证插件 `runner_config` 的往返保存，以及不会注入 Core 沙箱选择器。

此测试夹具不使用真实 Box、提供方凭据或生产资源。
