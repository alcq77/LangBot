# LangBot Blog → Wiki 文章同步

`langbot-app/langbot-landing-page/src/content/blog` 为文章的规范源。Wiki 将生成副本发布到 `{en,zh,ja}/articles/` 下，并将所有渲染图片本地保存在 `images/articles/` 中，从而避免 Wiki 页面依赖第三方外链图片。

<a id="run-locally"></a>

## 本地运行

从 Wiki 工作副本运行，且 landing-page 仓库作为同级工作副本存在：

```bash
node scripts/sync-blog-articles.mjs --source ../langbot-landing-page
node scripts/sync-blog-articles.mjs --check --source ../langbot-landing-page
node scripts/sync-blog-articles.mjs --check
npm test
```

同步程序：

- 要求英语和中文文章的 slug 集合一致；
- 存在规范日文文章时使用该版本，否则使用有明确标注的英文备用版本；
- 将导航分组为产品动态、技术实现、教程/集成和公告，并使用本地化标签；
- 将源图片复制、外部图片下载至 Wiki 仓库；
- 将 Markdown 图片 URL 改写为 Wiki 本地路径；
- 转义原本可能被解析为 MDX 表达式的正文；
- 以确定性方式替换生成的文章目录，并更新 `docs.json` 的文章标签页。

不要手动编辑生成的文章页面或镜像图片。请修复规范 Blog 原文或同步程序，再重新生成。

每日运行的 GitHub Actions 工作流用于恢复同步偏差。发布文章时仍应在同一任务内完成 Wiki 同步与验证，以免新 Blog 文章等待计划任务运行。
