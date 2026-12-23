# 仓库迁移后的文档发布

公开文档位于 `LangBot/docs/`，内部笔记位于 `dev-docs/`。
原有 27 个顶层内部条目（87 个文件）均无损迁移。
未压缩的子树导入保留了 `51dddcb3f891d60bc38645e88b2dbd515344da81` 的全部 888 次提交，
包括 452 个签名对象。使用 `git log 51dddcb3f891d60bc38645e88b2dbd515344da81 -- <original-path>`
检查原作者。导入已经合并，不得重写该历史。

## 发布来源

`langbot-app/langbot-docs` 是历史归档，而不是可写镜像。
发布过程中不拆分或推送内容到该仓库。
落地页仓库保留其子模块**路径** `docs`，但其 **URL** 为 `https://github.com/langbot-app/LangBot.git`，
跟踪 `master`。因此落地页构建在 `docs/docs/` 内运行文档包，
并将 `docs/docs/dist/public` 复制到 `public/docs`。
公网 URL 仍为 `https://langbot.app/docs/`；Vite 基础路径及规范站点 URL 保持不变。

主仓库同步任务只将落地页的 gitlink 推进到 LangBot `master`，随后同步
`RockChinQ/LangBot-LandingPage-Vue`。
它检查所更新的确切落地页修订版本上的 `.gitmodules`，拒绝旧仓库配置以及倒退/分叉。
绝不强制推送。

## 切换顺序

1. 合并配套落地页 PR：同时修改 `.gitmodules`、已固定的 `docs` gitlink 和 `scripts/build-embedded-docs.mjs`。
   验证其完整 `pnpm build`。
2. 合并主仓库发布变更。两个仓库均准备就绪前保持发布器禁用；
   新开关为 `DOCS_PUBLISH_ENABLED`，而非 `DOCS_MIRROR_ENABLED`。旧开关不启用这些任务。
3. 停止旧仓库 Blog、Wiki 及落地页工作流，并等待正在写入的任务结束。
   新发布链验证后，所有者可归档 `langbot-app/langbot-docs`。
   不要将禁用提交写入旧仓库作为新发布链的一部分。
4. 验证 `LANGBOT_WIKI_PUSH_TOKEN` 或已有的 `RELEASE_UPLOAD_GITHUB_TOKEN` 回退令牌
   有权访问 LangBot、落地页、生产 Fork 以及 Wiki。不在日志中记录任何令牌值。
   发布仅更新 gitlink/内容，永远不修改其他仓库工作流文件，无须文档镜像权限。
5. 在 LangBot 设置 `DOCS_PUBLISH_ENABLED=true`。在 **master** 分支触发
   `sync-landing-submodule.yml`。该工作流还会更新生产 Fork；确认其与落地页 main 一致，
   并观察对应 Cloudflare 部署，之后才验收切换。
6. 在 **master** 分支触发 `sync-github-wiki.yml` 和 `sync-blog-articles.yml`。
   Blog 任务仅提交 LangBot 的 `docs/` 文章路径，使用能触发后续落地页/Wiki 工作流的推送令牌。
   Wiki 图片及归属信息现在指向 LangBot 的 `master/docs`，新资源不再依赖归档仓库。
7. 检查 `/docs/`、en/zh/ja 指南页面、资源、网站地图、Markdown 导出、Wiki 内容及 Blog 幂等性。
   Wiki 构建成功并非已发布的证据：应检查独立发布任务。

## Context7

根目录 `context7.json` 遵循已发布的 Context7 模式并选择 `master:docs/en`。
Context7 当前解析器索引英文文档。旧嵌套所有权配置属于旧仓库，已移除；它不会转移 Context7 库所有权。
所有者必须在 Context7 中添加/刷新 `https://github.com/langbot-app/LangBot`，
合并后验证来自 `docs/en` 的结果。归档后，现有 `/langbot-app/langbot-docs` 索引仅是历史快照。
不可仅因该配置存在而报告索引刷新已完成。

## 本地验证与恢复

使用 Node.js 24。在 `docs/` 中运行 `npm ci`、`npm run typecheck`、`npm test` 和 `npm run build`。
在落地页初始化子模块并运行 `pnpm install
--frozen-lockfile`、`pnpm test` 和 `pnpm build`。

禁用 `DOCS_PUBLISH_ENABLED` 可暂停发布。
若落地页仍指向旧仓库或生产 Fork 已分叉，应通过审查过的变更协调，不可绕过同步检查。
在替代部署通过验证之前，保留上一个可用部署。
