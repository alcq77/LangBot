# 面向 fnOS 的 LangBot

本目录负责原生 fnOS 构建。目录外唯一的集成是[专用工作流](../../.github/workflows/build-fnos-fpk.yaml)。
Core、仓库内 SDK 及前端均从 Git `HEAD` 读取。打包前应提交这些输入的变更。
fnOS 模板及钩子来自工作树中的本目录。

## 构建未签名测试包

使用 Linux x86_64 或 aarch64、Git、带 Pillow 的 Python 3.12、带 npm 的 Node.js 22 及网络访问权限。Windows fnpack 可能丢失可执行位，因此在 Windows 上使用 Linux 工作流。从仓库根目录运行。

```bash
bash packaging/fnos/build.sh
bash packaging/fnos/build.sh --platform arm
FPK_VERSION=v4.12.2-5 bash packaging/fnos/build.sh --platform x86
```

默认构建两种架构。构建器将选定的已提交路径导出到临时目录，使用前端声明的 pnpm 版本及冻结锁文件，并仅将构建后的 WebUI 复制至运行时树。
下载 SHA-256 固定的 [fnpack 1.3.4](https://developer.fnnas.com/docs/cli/fnpack/)，并从 Core 锁文件中匹配且经散列检查的 wheel 提取一个 Linux uv 可执行文件。
检查仓库内 SDK，然后执行 `fnpack build --nosign`，验证两层归档后将结果复制到 `packaging/fnos/dist/`。

- `langbot-<version>-fnos-x86.fpk` 面向 x86_64。
- `langbot-<version>-fnos-arm.fpk` 面向 aarch64。
- 每个包均有对应 `.sha256` 文件。从输出目录通过 `sha256sum -c *.fpk.sha256` 验证。

默认版本来自 Core 项目元数据。显式 `FPK_VERSION` 优先。构建器去掉前导 `v` 与尾部 `-fnos`。
对于仅有 `X.Y.Z` 的版本，若 `FPK_REVISIONS` 列有打包修订号则追加它。
Core `4.12.2` 与标签 `v4.12.2` 均产生 `4.12.2-5`。显式 `X.Y.Z-R` 保留修订号。
版本标签不选择源码检出版本。

开发版本如 `4.12.3.dev0` 在 manifest 中映射为 `4.12.3-0`。开发构建保留在测试设备上。
文件名保留开发标签。本构建器不支持其他预发布后缀。

手动 Actions 运行及打包 Pull Request 生成测试制品。带 `v` 标签的已发布非预发布 Core 版本通过独立、具有写权限的作业附加两种未签名软件包及校验和。任何作业均不导入证书。
将所有私钥、CSR、开发者证书及签名包保存在检出目录及所有同步文件夹之外。
[开发者中心](https://developer.fnnas.com/docs/quick-started/app-signing/) 要求提交应用商店前单独签名构建。
绝不要向其提交未签名制品。

## 应用商店本地离线构建

在发布检出版本上执行 `python3 -m pip install packaging` 与 `bash packaging/fnos/build.sh --bundle-deps`。
这会向未签名文件名追加 `-offline`。保持签名独立且在本地完成。
构建对每种架构从冻结导出中选择 Linux CPython 3.12 发行包，验证锁定散列，并包含 `build-tools.txt` 中固定的构建工具。
构建后端变化时重新检查这些固定版本。签名前在两种架构上分别使用空数据共享目录及无网络环境测试。

## 安装与升级

选择端口后，安装向导要求用户确认初始设置可能需要 5–10 分钟。升级跳过此步骤。

启用 Core 遥测时，现有实例心跳将 `deploy_source` 报告为 `fnos_x86_64` 或 `fnos_arm64`，并以 fnOS 包版本（`TRIM_APPVER`）作为 `deploy_tool_version`。
版本不存在时 Core 予以省略。启动器不新增网络请求，也不改变 `space.disable_telemetry`。

LangBot 图标使用选定的 HTTP 端口，在浏览器标签页或外部 Web 视图中打开 WebUI。
两个 [fnOS 入口定义](https://developer.fnnas.com/docs/core-concepts/app-entry/) 均使用 `type=url`。

启动器在启动 Core 前，将 `LANGBOT_PLUGIN_FILE_STORAGE_DIR` 设置为解析后的共享目录路径下的 `temp/lbp`。
SDK 拒绝传输路径中的符号链接，包括兼容性 `data/` 链接。
若 WebUI 打开但插件不可用，在应用日志中检查 `Connected to instance-scoped plugin runtime` 及 `Connected to Box runtime via stdio`。
NAS 上默认插件健康端点是 `http://127.0.0.1:5401/healthz`。

已安装插件各有独立的 `plugin-runtime/installations/<id>/rpc-transfer` 目录。
fnOS 构建在暂存 SDK 的 `PluginArtifactStore` 构造器调用中解析 `data/` 别名。
这使运行时及 worker 使用相同物理路径，而不将 fnOS 环境传给插件。SDK 改变时审核此打包调整。

[manifest 中的向导端口](https://developer.fnnas.com/docs/core-concepts/manifest/) 要求 fnOS 1.2.1200 或更高版本。默认 5300。
升级时重新输入现有端口以保持它。升级向导将其留空，避免无声重置自定义端口。自定义 Webhook 域名保留。

包使用专用 `langbot` 应用用户，并声明 `nodejs_v22` 及 `python312`。
先安装这些 fnOS 先决条件。在线软件包在安装及升级期间依次尝试清华、阿里云、PyPI。
离线软件包仅使用捆绑 wheelhouse 获取 Python 依赖，包括 SeekDB、Milvus 和 Valkey。插件及外部服务仍可能需要网络访问。
失败时检查数据共享目录中的 `logs/install-debug.log` 或 `logs/upgrade-debug.log`。

使用 `ai.langbot` 的**旧安装**具有独立应用 ID 及共享目录。停止服务后备份旧数据。
保留原始备份，单独安装 `langbot`，停止它，再将应用数据迁移至 `langbot/data`，并赋予新软件包用户权限。
保留新安装的虚拟环境及缓存。在停用旧实例前，验证配置、数据库、插件及知识库。
不进行自动跨 ID 迁移。如果旧版 `target/langbot/data` 目录不同于持久数据共享目录，生命周期脚本将停止以待人工恢复。

## 验证

测试时除 Pillow 外安装 PyYAML 及 packaging。

```bash
python3 -B -m unittest discover -s packaging/fnos -v
for script in packaging/fnos/build.sh packaging/fnos/app/setup.sh packaging/fnos/cmd/*; do bash -n "$script" || exit 1; done
```

发布前在 fnOS 上分别测试每种架构的全新安装、非默认端口、冲突端口、重启、同 ID 升级及保留数据的卸载。
验证 UI 能打开、现有数据仍可读取、插件运行时随应用停止。旧版迁移应在旧数据的副本上单独检查。
