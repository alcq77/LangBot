# 插件依赖管理

## 基于期望状态的制品安装

LangBot 将市场、GitHub 及上传的插件软件包作为以摘要寻址的制品发送给 Runtime。
在任何已启用的制品工作进程启动前，Runtime：

1. 将已验证制品的 `requirements.txt` 解析为 PEP 508 依赖项。
2. 将依赖安装在可写暂存目标中，不修改 Runtime 自身的 Python 环境。
3. 拒绝符号链接，并验证已安装发行包的元数据。
4. 原子发布依赖树到 `data/plugin-runtime/environments/sha256/<environment-digest>` 并设为只读。
5. 将该依赖树添加到匹配工作进程的 Python 导入路径。

环境摘要包含制品及依赖摘要、Python ABI、Runtime 版本、安装器模式及 Runtime 配置档。
因此，同一已验证制品可以跨安装复用一个不可变依赖树，而不会共享可写插件状态。
并发准备操作串行执行；失败时不会留下已就绪或半发布的依赖树。

准备失败时，应用和协调操作报告 `state=failed` 及
`error_code=dependency_prepare_failed`，且不启动工作进程。
重新应用同一期望修订版本会重试准备操作。

制品 `requirements.txt` 文件不能包含 pip 控制选项，比如 `--index-url`、`--extra-index-url`
或者嵌套的 `-r` 文件。索引及信任配置由 Runtime 进程通过
`LANGBOT_PLUGIN_PYPI_INDEX_URL` 和 `LANGBOT_PLUGIN_PYPI_TRUSTED_HOST` 管理。

## OSS 开发配置档

`oss_dev` 配置档使用 Runtime 解释器及允许列表限定的子进程环境直接运行 pip。
pip 仅写入环境暂存目标；工作进程继续使用可信 Runtime 解释器，同时借助 `PYTHONPATH` 加载已发布依赖树。

由于 `data/plugin-runtime` 是标准 Runtime 持久卷，准备完成的依赖能够跨容器重建保留。
不同插件制品的依赖绝不会安装至容器全局虚拟环境，也不会互相覆盖。

在 POSIX 系统中，直接工作进程通过 stdio 与 Runtime 通信。
Windows 下 Runtime 仍负责拥有和回收子进程，但工作进程使用已认证的回环 WebSocket 端点，
因为 asyncio 子进程管道与所需的 Windows 事件循环行为不兼容。

## 共享多租户配置档

`shared` 配置档在受策略限制的 nsjail 中准备同样的不可变环境。
pip 仅能访问可写暂存目标与临时目录。完成的依赖树以只读方式挂载至每个匹配的插件工作进程，
而可信 Runtime SDK 路径仍位于 `PYTHONPATH` 首位。

## 旧式 OSS 安装

存放于 `data/plugins/<author>__<name>` 的旧式 OSS 安装保留兼容路径。
Runtime 启动时，每个旧式插件获得一个启用 `system_site_packages` 的本地 `.venv`，
协调其依赖并以该解释器启动插件。
此路径独立于上文所述基于期望状态的制品环境。
