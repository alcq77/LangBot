# 插件端到端冒烟测试

通过浏览器优先流程与 API/日志诊断验证 LangBot 插件行为时，参考本文档。

## 测试数据

使用自带的本地插件源码：

```text
fixtures/plugins/qa-plugin-smoke
```

它注册：

- 插件 ID：`qa/plugin-smoke`
- 工具：`qa_echo(text: string)`，返回 `qa-plugin-smoke:<text>`
- 工具：`qa_plugin_echo(text: string)`，返回 `qa-plugin-smoke:<text>`
- 工具：`qa_plugin_sleep(seconds: number, text: string)`，在有上限的延迟后返回 `qa-plugin-smoke:sleep:<seconds>:<text>`
- 页面：`smoke`，带 HTML 资源及后端页面 API 哨兵标记 `qa-plugin-smoke-page`

## 被测 SDK

验证本地 SDK 构建时，将其安装至 LangBot 工作树的虚拟环境：

```bash
cd "$LANGBOT_REPO"
uv pip install -e ./sdk          # or another SDK build under test
uv run --no-sync python -c "import langbot_plugin, pathlib; print(pathlib.Path(langbot_plugin.__file__).resolve())"
```

输出路径必须指向本地 SDK 源码树。启动及测试 LangBot 使用 `uv run --no-sync`；
直接运行 `uv run` 可能同步锁文件并恢复 PyPI 软件包。

## 构建测试插件

从测试插件目录中使用 LangBot 实际运行的同一 SDK 构建：

```bash
cd skills/langbot-testing/fixtures/plugins/qa-plugin-smoke
"$LANGBOT_REPO/.venv/bin/lbp" build
```

`dist/` 中生成的 zip 即为从 WebUI 上传的文件。

## 浏览器流程

1. 启动或验证后端及前端。
2. 打开 `LANGBOT_FRONTEND_URL`。
3. 初始化测试实例或登录。
4. 进入 `Plugins`（插件）。
5. 选择本地插件安装，并上传生成的 `qa-plugin-smoke` zip。
6. 等待安装任务完成。
7. 确认插件列表/详情显示 `QA Plugin Smoke`、`qa_echo` 和 `Smoke Page`。
8. 如果侧边栏中出现插件扩展页面，打开它，验证是否渲染哨兵文本。

## 诊断检查

仅使用 API 检查确认界面所触发的实际行为：

- `GET /api/v1/plugins` 中包含状态已初始化的 `qa/plugin-smoke`。
- `GET /api/v1/tools` 包含 `qa_echo`、`qa_plugin_echo`、`qa_plugin_sleep`。
- `POST /api/v1/plugins/qa/plugin-smoke/page-api` 带 `page_id=smoke`、`endpoint=/ping`、
  `method=GET` 时返回 `qa-plugin-smoke-page`。
- 后端日志包含 `Connected to plugin runtime`，且没有 `Action ... call timed out` 条目。

## 清理

记录测试结果后，通过 WebUI 或 `DELETE /api/v1/plugins/qa/plugin-smoke?delete_data=true`
删除 `qa/plugin-smoke`。
