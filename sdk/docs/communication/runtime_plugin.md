# 运行时与插件之间的通信协议

<a id="initialize-sequence"></a>

## 初始化顺序

1. 建立连接
2. 插件调用 `register_plugin`
3. 运行时使用插件配置调用 `initialize_plugin`
4. 运行时调用 `get_plugin_container`
