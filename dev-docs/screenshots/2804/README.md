# #2804 安装后续操作 — 截图证据

使用 Playwright 在真实 Vite 开发服务器上采集截图，API 为模拟实现（无后端）。
`before` 对应 `master@09ef402a`；`after` 对应此分支最新提交。

| 截图 | 证明内容 |
| --- | --- |
| `compare-multi.png` | 包含 Runner + Tool + Command + KnowledgeEngine 的插件，每种独立操作显示一行，且流水线步骤恰好出现一次，满足“相同类型不重复”标准。各行位于横幅内部的一条分隔线下，而非各自带边框；整行均可点击并直接打开创建表单（`?id=new`）。此前：无内容。 |
| `compare-parser.png` | 仅包含 Parser 的插件不增加后续操作，横幅在两种版本中均维持单行。 |
| `compare-review.png` | 存在待权限审查时，横幅变为琥珀色并带盾牌（代表待操作，而非成功），唯一一行为 Review；后续操作不与其争夺注意力。 |
| `compare-multi-zh-Hans.png` / `compare-multi-zh-Hant.png` | 中文呈现。文案为原生中文，不是逐字翻译英文；繁体区域中的插件称谓与所在文件其余部分一致。 |
| `full-review-list.png` | 对话框之外的待审查列表区域。与对话框横幅使用相同琥珀色和标题加分隔行的样式；Review 按钮增加与对话框行相同的盾牌和尾部箭头。两个调用位置共享短文本及完整标签。 |
| `compare-review-zh-Hans.png` / `compare-review-zh-Hant.png` | 待审查项以与后续步骤相同的行布局呈现（横幅分隔线下的图标、文本及箭头），使用琥珀色而非绿。可见文字缩短为 Review / 审阅 / 審閱，完整措辞置于 `aria-label` 中；待审查横幅使用 插件 代替 外掛。 |
| `full-narrow-focus-zh-Hans.png` | 宽度为 390 px 时各行保持全宽；Tab 可到达首行并显示焦点环，Enter 打开创建表单。 |

复现：

```sh
cd web
pnpm exec playwright test --config playwright.followup-shots.config.ts
```

测试规范断言渲染出的链接，因此如果截图内容与组件发生偏差，测试会失败。
在 `master` 上，多组件用例失败（缺少链接），其他两个用例通过；这组对照是回归证据。

## 国际化

全部八个区域语言均包含这些键（`node web/scripts/check-i18n.mjs` 通过）。
文案分别按语言撰写，而非照搬英文句式：

- 英文原文的三行均重复“for this plugin”，并各自添加“Next:”前缀；
  现在使用统一的 `nextSteps` 标题，每行只保留动词及名词，此前含冒号的五种语言也去掉冒号。
- `zh-Hant` 曾在同一区块混用 外掛 与 插件（`installComplete` 使用 外掛，
  相邻的 `updateComplete` 使用 插件）；现在均使用 插件，与所在文件其他措辞一致。
- `ja-JP` 使用其余文案中统一的全角冒号。

两个中文用例均由测试规范经过断言，而非仅凭肉眼检查：验证准确的链接文本，以及流水线步骤仍然只含一个链接。
