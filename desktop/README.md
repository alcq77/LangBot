# LangBot Desktop（Beta）

一个小型托盘应用，用于在个人电脑（Windows 和 macOS）上安装并运行 LangBot。
这是亲自试用的入口；需要全天在线的机器人适合使用 [LangBot Cloud](https://cloud.langbot.app)，
应用的面板和托盘菜单也会提示这一点。

## 工作原理

```
LangBot Desktop (Tauri v2, system WebView)
├── control panel (React, this directory's src/)
├── tray menu: open panel / open LangBot / start / stop / settings / check for updates / Cloud / quit
└── lbctl sidecar (bundled release binary)
      └── lbctl native driver: uv + managed Python 3.12 + venv + `langbot` from PyPI
            └── LangBot Core :5300 (web UI + API), Plugin Runtime, Box (host backend)
```

- 应用从不重新实现部署。每项生命周期操作运行 `lbctl <install|start|stop|restart|upgrade> --dir <instance> --output json`；
  stderr 步骤行（`✓ Download uv 3.8s`）驱动安装进度视图。
- Core 无法冻结为单一可执行文件：它用 `sys.executable` 启动 Plugin Runtime、Box 及插件 worker，
  且插件各自拥有 pip venv。lbctl 的原生驱动器转而提供真实解释器。
- 实例：lbctl 实例 `desktop` 位于 `~/.langbot/instances/desktop`
  （Windows 为 `%LOCALAPPDATA%\LangBot\instances\desktop`；`LANGBOT_HOME` 可覆盖）。
  它与直接使用 lbctl 安装的 `default` 实例独立。
- 端口：安装时分别选择从 5300（Web/API）和 5401（插件调试）开始的首个空闲端口。
- 生命周期：安装后应用禁用 lbctl 自启动（LaunchAgent / 登录项），故 LangBot 在应用运行时运行。
  打开应用即启动已安装实例；关闭面板仍保留托盘运行；「退出」停止 LangBot 并退出应用。
- 「打开 LangBot」在独立应用窗口打开本地 Web UI。该窗口加载 `http://127.0.0.1:<port>`，
  没有 Tauri IPC 权限（参见 `src-tauri/capabilities/default.json`）。

## Runtime 设置

齿轮图标（或托盘「Runtime 设置」）打开设置页：

| 设置 | 存储位置 | 应用方式 |
| --- | --- | --- |
| HTTP/HTTPS 代理、Webhook 基础 URL、GitHub 镜像、工具调用超时、Box 模式（本机 / Docker / 关闭） | `data/config.yaml` 键 `proxy.*`、`api.webhook_prefix`、`plugin.github_mirror.enabled`、`plugin.tool_call_timeout_seconds`、`box.enabled` / `box.backend` | `lbctl sysconfig set`（保留文件布局，报告环境覆盖项） |
| 环境变量 | 应用配置目录内的 `settings.json` | 传给每次 lbctl 调用；lbctl 的进程模式运行器（macOS/Windows 且自启动关闭）将它们传给 Core、Plugin Runtime 及 Box |

LangBot 运行时保存设置将使其重启。
其他设置使用「打开 config.yaml」。
当前不可在此编辑：HTTP 端口和插件 PyPI 索引（两者位于 lbctl 部署记录，每次启动时重新应用为环境变量）。

## 更新

应用检查两类更新：较新的启动器（LangBot Desktop 本身）及较新的 LangBot 版本。
「自动检查更新」开启时（默认，设置 → 更新），应用在启动约 20 秒后检查，保持打开时每 6 小时检查。
设置及托盘菜单也有「检查更新」供按需检查。
检查仅报告：面板显示「立即更新」/「稍后」选项（「稍后」隐藏该版本，直至更高版本出现），
不自动安装任何内容。代码：`src-tauri/src/updates.rs`、`src/Updates.tsx`。

| | 如何发现 | 如何安装 |
| --- | --- | --- |
| LangBot | `lbctl upgrade --dry-run`（升级将安装的版本） | `lbctl upgrade --yes --verbose`。面板将 lbctl 13 个步骤分组为五个阶段：检查、下载并安装新版本（LangBot 保持运行）、停止并备份数据、启动、健康检查。失败时 lbctl 恢复此前版本和数据。 |
| 启动器 | Tauri 更新器（`tauri-plugin-updater`）读取 `https://download.langbot.app/desktop/updater.json`，再读取 `langbot-app/langbot-desktop` 最新 GitHub Release 上的同一文件 | 下载当前操作系统及 CPU 的软件包（以字节显示进度），使用 `tauri.conf.json` 中的 `plugins.updater.pubkey` 验证签名，停止 LangBot，安装并重新打开应用，由应用再次启动 LangBot。 |

各平台启动器更新：

- **Windows**（`windows-x86_64`）：软件包为 NSIS 安装器。它以被动模式运行（进度窗口，无提问；按用户安装，因此无需管理员提示），
  并重新打开应用。必须先停止 LangBot：脱离的 `lbctl _native-run` 监管进程从安装的 `lbctl.exe` 运行，
  Windows 无法覆盖正在运行的可执行文件。安装器启动后应用进程退出；
  若取消安装器或失败，从开始菜单重新打开 LangBot（此前版本仍已安装）。
- **macOS**（`darwin-aarch64`、`darwin-x86_64`）：软件包为 `LangBot.app.tar.gz`；
  更新器原位替换应用包，并通过 `open` 重新打开应用。
  用户无法写入应用所在文件夹时（标准账户和 `/Applications`），macOS 请求管理员密码。
  从挂载磁盘映像启动的应用，或从 Downloads 启动且仍处于隔离状态的应用
  （Gatekeeper 从只读「AppTranslocation」副本运行），无法替换自身：
  应用检测这一情况并提示用户将 LangBot 移入 Applications，
  提供下载页链接而非「立即更新」。更新器写入的文件不带隔离属性，更新后未签名应用提示不再出现。
- Intel 构建保持 Intel 构建（包括 Rosetta 下），Windows x64 构建在 Arm PC 上也更新为 x64：
  目标在编译时固定。
- 更新请求使用启动器的网络设置（见下方系统代理）：优先采用环境变量中的代理，
  然后在启用传递时采用系统代理，否则直接连接。
  仅 SOCKS 的代理不用于更新请求。
- 若在安装器运行前更新失败（下载、签名、停止 LangBot、应用包替换），当前版本继续运行；
  若更新曾停止 LangBot 则重新启动，面板提供「重试」及下载页。

使用 `tauri dev` 构建或没有应用包的构建，绝不提供启动器原位更新。

### 签名和发布制品

更新软件包用 Tauri 更新器密钥签名（minisign，与操作系统代码签名无关）。
公钥位于 `tauri.conf.json`；私钥及其密码为
`langbot-app/langbot-desktop` 的 `TAURI_SIGNING_PRIVATE_KEY` / `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` 秘密。
丢失私钥意味着已安装应用不能自行更新，用户必须手动重新安装，因此请保留备份。

`tauri build` 在每个签名记录应用版本，
`plugins.updater.requireSignedVersion` 使应用拒绝签名版本与 Manifest 宣布版本不同的软件包。
因此遭篡改的 Manifest 无法将较旧签名发布冒充新版本。

`bundle.createUpdaterArtifacts` 在 `tauri.conf.json` 中关闭，所以本地构建及此仓库 CI 不需要密钥。
`langbot-app/langbot-desktop` 发布工作流将其开启（`--config '{"bundle":{"createUpdaterArtifacts":true}}'`），
在 macOS 上添加 `LangBot.app.tar.gz` + `.sig`，Windows 上为 NSIS 安装器添加 `.sig`，
并发布 `updater.json`（版本、各平台 URL 及签名）。
下载镜像用镜像 URL 重新发布。

## 系统代理

从 Finder / 开始菜单启动的应用没有 `*_PROXY` 变量；
但 macOS 和 Windows 上 uv（reqwest）仍使用操作系统代理，而 lbctl 的 Go 镜像探测不使用。
设置 → 系统代理 →「将系统代理传递给 LangBot」（默认开启）读取操作系统代理
（`scutil --proxy`、Windows Internet Settings 注册表键），
将其作为 `HTTP_PROXY` / `HTTPS_PROXY` / `ALL_PROXY` / `NO_PROXY`
（环回地址始终绕过代理）传至每次 lbctl 调用，因此 lbctl 探测、uv 和 LangBot 使用相同路径。
关闭时：Desktop 传递 `LBCTL_SYSTEM_PROXY=off`（lbctl v0.6.12+ 遵守：
直接探测、uv 使用 `NO_PROXY=*`、Core 无代理变量）。
环境变量中设置的代理变量优先。
代码：`src-tauri/src/sysproxy.rs`。

## 迁移已有实例

存在其他 lbctl 管理的实例时（`lbctl list`，排除已删除及 Desktop 自有实例），
欢迎卡片及 Runtime 设置显示「迁移至 Desktop」。
Desktop 已安装时，对话框预览 `lbctl migrate --from <dir> --to <desktop> --dry-run`
（驱动器、版本、文件/大小、警告）；否则先安装 Desktop。
此操作运行 `lbctl migrate ... --yes --verbose`（lbctl ≥ v0.6.11）：
停止两个实例，备份 Desktop 数据、复制、修正配置、关闭源实例自启动（源实例保留）、
启动 Desktop，失败时回滚。

## 使用情况遥测

启动器向 `https://space.langbot.app/api/v1/telemetry` 报告匿名 `desktop_event` 记录（契约：LANG-987）：
`app_launch`、`install`、`start`、`stop`、`restart`、`upgrade`、`app_update`、`configure`、
`check_update`、`open_dashboard`、`open_browser`、`cloud_cta_click`、`quit`，
每项均带结果、持续时间及来源（面板 / 托盘 / 启动 / 设置）。
每条记录携带每安装的随机 ID、应用 / Core / lbctl 版本、操作系统、架构及语言环境。
失败时附加 lbctl 失败步骤和错误文本，其中 home 目录替换为 `~`；
`configure` 只添加已更改的键名称。
不包含聊天内容、配置值或路径。

关闭开关：Runtime 设置中的「发送匿名使用数据」开关，或 `LANGBOT_TELEMETRY=0`。
`LANGBOT_DESKTOP_TELEMETRY_URL` 可将其指向其他地址用于测试。
代码：`src-tauri/src/telemetry.rs`。

## 开发

前置条件：Node 22、Rust stable，Linux 上还需要 Tauri 系统包
（`libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev`）。

```bash
cd desktop
npm install
npm run fetch-lbctl          # downloads + verifies lbctl for the host target into src-tauri/binaries/
npx tauri dev
```

`node scripts/fetch-lbctl.mjs --target <triple> --version vX.Y.Z` 获取另一目标或 lbctl 发布版本；
默认版本在脚本中固定。

## 构建

CI：`.github/workflows/build-desktop.yaml`（手动触发及涉及 `desktop/` 的 PR）
构建未签名安装器作为工作流制品：

| 制品 | 内容 |
| --- | --- |
| `langbot-desktop-macos-arm64` | Apple silicon 的 `.dmg` |
| `langbot-desktop-macos-x64` | Intel Mac 的 `.dmg` |
| `langbot-desktop-windows-x64` | NSIS `*-setup.exe`（每用户安装，无需管理员） |

该工作流从不创建 GitHub Release。

本地：`npx tauri build --target <triple>`。

## 未签名 Beta：用户会看到什么

Beta 未进行代码签名（macOS 应用包仅 ad-hoc 签名）。

- macOS：首次打开被阻止（「Apple 无法验证……」）。
  打开**系统设置 → 隐私与安全性**并点击**仍要打开**，或运行 `xattr -dr com.apple.quarantine /Applications/LangBot.app`。
- Windows：SmartScreen 显示「Windows 已保护你的电脑」。点击**更多信息 → 仍要运行**。
- Windows：首次启动 LangBot 可能显示 Windows 安全提示，询问是否允许 `python.exe` 使用公共网络。
  无论是否允许，本地使用均有效；仅其他设备访问 LangBot 时需允许。
  组织管理的电脑上「允许」按钮可能禁用；关闭提示即可。

## 已知限制

- 首次安装下载约 300 MB（Python、uv、软件包），首次启动 Core 初始化数据库，预计 3–6 分钟。
  随后启动只需数秒。
- 运行时约 500 MB RAM。
- Box 使用 lbctl 的原生默认值（host 后端）：智能体命令以当前用户身份在无沙箱环境运行。
- 从 Finder 启动的 macOS 应用获取最小 `PATH`，因此需要 `node`/`npx` 的 stdio MCP 服务器可能找不到它们。
- Desktop 可与已有 lbctl 原生实例并行运行（需要随附 lbctl v0.6.10 或更高版本）。
  它选择自身 HTTP 和 Plugin Runtime 调试端口。
  若该实例已占用 Box 端口 5410，Desktop 仍可运行，但 Box 内的 stdio MCP 服务器不可用。
- v0.1.0-beta.3 之前的发行版无更新器：需手动安装一次较新发行版。
