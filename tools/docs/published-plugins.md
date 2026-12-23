# 回归测试中的已发布插件

`tools.runners.regression_ci` 和 `tools.runners.regression_job` 默认使用官方 LangBot 市场最新发布的
LocalAgent、LangRAG 及 GeneralParsers 软件包。插件准备发生在业务测试之前。
每次运行仅为每个插件读取一次 `latest_version`，下载确切版本；
如果元数据、下载、软件包身份、安装或初始化失败，则运行失败。
不会回退到旧版本、缓存包或源码检出目录。

源码运行器需要常规 Core/SDK 依赖、Docker 及 `lbctl`：

```sh
python -m tools.runners.regression_ci --lbctl /path/to/lbctl --output /path/to/new-run
```

已发布的部署运行器使用现有任务配置：

```sh
python -m tools.runners.regression_job run --profile tools/profiles/job.json --output /path/to/new-run
```

任务的默认 `plugin_mode` 为 `published`；其套件的 `plugins` 条目由已发布包准备流程替换。
在任务 JSON 中设置 `"plugin_mode": "profile"`，可显式使用套件已有的本地/GitHub/市场输入。
对于源码开发，`python -m tools.runners.regression_ci --plugins /path/to/langbot-plugins`
保留从源码检出目录打包的方式。

每次使用已发布插件的运行都会在输出目录下保留 `plugins/manifest.json` 及下载的 ZIP。
清单记录官方元数据/下载 URL、选定版本、SHA-256 哈希和安装读回结果（实际版本、启用状态及初始化状态）。
归档身份/版本必须与发布元数据一致；CLI 必须报告同一版本已启用并初始化。
依赖或 SDK 不兼容属于准备失败，不会降级处理。

重放此前某次运行时，向源码运行器传入其清单：

```sh
python -m tools.runners.regression_ci --lbctl /path/to/lbctl --output /path/to/replay --plugin-manifest /path/to/earlier/plugins/manifest.json
```

对于部署运行器，在任务 JSON 中设置 `"plugin_manifest": "/path/to/earlier/plugins/manifest.json"`。
相对路径以任务配置目录为基准解析。
重放从官方市场下载记录的版本，不查询最新元数据，且要求与记录的哈希一致。
软件包缺失或改变则失败；将清单及 ZIP 保留为证据。
提供的 URL 不得把重放重定向到其他注册中心，也不得添加其他插件身份。

安装使用 `lbctl plugin install local --file <downloaded-ZIP> --wait`，
确保安装字节就是记录哈希的字节。这验证已发布软件包的兼容性及初始化，
但不验证市场安装/升级端点本身。工作流调用方必须省略显式 `--plugins` 参数，
才能选择默认的已发布包模式。
