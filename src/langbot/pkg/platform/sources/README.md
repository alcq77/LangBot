# 旧版适配器（冻结）

本目录中的单文件适配器均为**旧版且不再更新**。

- 不要在此修改、修复或扩展任何内容，也不要向本目录添加新适配器。
- 新的平台适配器及所有适配器工作均进入 `src/langbot/pkg/platform/adapters/<platform>/`（基于事件的适配器布局： `adapter.py`, `event_converter.py`, `message_converter.py`, `api_impl.py`, `platform_api.py`, `types.py`, `errors.py`, `manifest.yaml`）。如果一个平台只存在于此处，将其移植至 `adapters/`，而非在此打补丁。
- 参考： `dev-docs/event-based-agents/03-adapter-structure.md`, `01-event-system.md`, `02-platform-api.md`, and `dev-docs/event-based-agents/adapters/acceptance-checklist.md`.

## 社区维护适配器

以下适配器**不由 LangBot 团队维护**，保留供既有用户使用，由社区维护，且在适配器选择页标注「社区维护」（其 manifest 中的 `spec.community_maintained: true`）：

- Satori (`satori.py`)
- Matrix (`matrix.py`)
- Mattermost (`mattermost.py`)
- KOOK (`kook.py`, 及 `../adapters/kook/`)
- `legacy/` 下所有适配器 (GeWeChat, Nakuru, qq-botpy)

官方团队不修复这些适配器缺陷、不测试或保证兼容性。自动化测试不覆盖它们。欢迎社区提交 PR。

## 社区维护的适配器

以下适配器**不由 LangBot 官方维护**。它们保留在仓库中供现有用户继续使用，由社区维护；在适配器选择页上会标注「社区维护」（manifest 中的 `spec.community_maintained: true`）：

- Satori（`satori.py`）
- Matrix（`matrix.py`）
- Mattermost（`mattermost.py`）
- KOOK（`kook.py` 以及 `../adapters/kook/`）
- `legacy/` 目录下的全部适配器（GeWeChat、Nakuru、qq-botpy）

官方不负责修复问题、不做测试，也不保证兼容性，自动化测试不覆盖这些适配器。欢迎社区提交 PR。
