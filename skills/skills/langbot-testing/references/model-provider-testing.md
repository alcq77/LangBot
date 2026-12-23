# 模型提供方测试

<a id="goal"></a>

## 目标

验证能否通过 WebUI 添加模型提供方、配置密钥并进行测试。

<a id="rules"></a>

## 规则

- 切勿输出 API 密钥或令牌的值。
- 优先使用用户环境或密钥管理器提供的测试密钥。
- 保存提供方配置后，如 WebUI 提供测试按钮，请使用该按钮。
- 不仅要检查表单是否保存，还应执行一次小型 Chat Debug Chat 测试，以确认提供方可用。

<a id="deepseek-flow"></a>

## DeepSeek 流程

1. 打开 `skills/.env` 或当前用户提供的环境中的 `LANGBOT_FRONTEND_URL`。
2. 前往 `Models`。
3. 添加或编辑 DeepSeek 提供方。
4. 根据当前界面填写必需的基础 URL、API 密钥和模型字段。
5. 点击提供方或模型的测试按钮。
6. 如果界面测试成功，通过 Chat Debug Chat 发送一条消息进一步验证。

<a id="completion-signal"></a>

## 完成标志

报告提供方名称、模型名称、界面测试结果及 Chat Debug Chat 结果。不要包含任何密钥。
