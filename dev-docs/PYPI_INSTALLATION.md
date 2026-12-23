# LangBot PyPI 软件包安装

> **终端用户：** 请使用一键安装程序：`curl -fsSL https://langbot.app/install.sh | bash`（macOS/Linux）
> 或 `irm https://langbot.app/install.ps1 | iex`（Windows）。
> 它会安装 [lbctl](https://github.com/langbot-app/langbot-cli)，部署 LangBot 并保持可升级。
> 下文的 `uvx` / `pip` 方式保留用于开发与快速实验。

## 使用 uvx 快速开始

如需一次性本地运行且不使用 lbctl（仅用于开发/快速测试）：

```bash
uvx langbot
```

上述命令会自动下载并运行最新版本 LangBot。

SeekDB 支持为可选能力，上述命令不安装此能力。如需使用 SeekDB 向量数据库或内置 SeekDB 嵌入模型，
请通过 `seekdb` 附加依赖运行 LangBot：

```bash
uvx --from 'langbot[seekdb]@latest' langbot
```

该附加依赖包含原生依赖，其支持的操作系统范围可能比 LangBot 更窄。
特别是目前的 Apple Silicon wheel 要求 macOS 15 或更高版本。默认 Chroma 后端没有该要求。

## 使用 pip/uv 安装

也可以将 LangBot 作为普通 Python 软件包安装：

```bash
# Using pip
pip install langbot

# Using uv
uv pip install langbot

# Include optional SeekDB support
pip install 'langbot[seekdb]'
# or: uv pip install 'langbot[seekdb]'
```

然后运行：

```bash
langbot
```

也可使用 Python 模块语法：

```bash
python -m langbot
```

## 安装及前端

发布到 PyPI 时，LangBot 软件包含预构建前端文件，无须另行构建前端。

## 数据目录

作为软件包运行时，LangBot 会在当前工作目录中创建 `data/` 目录，存储配置、日志及其他运行数据。
可从任何目录运行 LangBot，它会在该目录中准备数据目录。

## 命令行选项

LangBot 支持以下命令行选项：

- `--standalone-runtime`：使用独立插件运行时
- `--debug`：启用调试模式

示例：

```bash
langbot --debug
```

## 与其他安装方式比较

### PyPI 软件包（uvx/pip）
- **优点**：易于安装和更新，无须克隆仓库或构建前端。
- **缺点**：开发和自定义的灵活性较低。

### Docker
- **优点**：环境隔离，部署方便。
- **缺点**：需要 Docker。

### 手动源码安装
- **优点**：完全控制，易于自定义和开发。
- **缺点**：需要构建前端及手动管理依赖。

## 开发

若需贡献代码或定制 LangBot，仍应通过克隆仓库采用手动安装方式：

```bash
git clone https://github.com/langbot-app/LangBot
cd LangBot
uv sync
cd web
npm install
npm run build
cd ..
uv run main.py
```

## 更新

更新至最新版本：

```bash
# With pip
pip install --upgrade langbot

# With uv
uv pip install --upgrade langbot

# With uvx (automatically uses latest)
uvx langbot
```

## 系统要求

- Python 3.11 及以上（低于 Python 4）
- 操作系统：Linux、macOS 或 Windows

## 与源码安装的区别

从 PyPI 软件包（经 uvx 或 pip）运行 LangBot 与从源码运行相比，存在以下行为差异：

1. **版本检查**：Python 版本不兼容时，软件包版本不会提示用户输入，只输出错误消息并退出。
   因此兼容容器和 CI/CD 等非交互式环境。
2. **工作目录**：软件包版本不要求从 LangBot 项目根目录运行，可以从任何目录运行 `langbot`，
   并在当前工作目录创建 `data/`。
3. **前端文件**：前端已预构建并包含于软件包中，无须单独运行 `npm build`。

这些差异是有意设计，使软件包更易于使用且适用于多种部署场景。
