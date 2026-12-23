# 运行时配置与共享运行时注意事项

`execution.sharedRuntime: shared-runtime-v1` 和 `execution.componentModel: stateless-v1` 表示单个插件工作进程可承载 StickerHub 制品的多个安装实例。因此每次 Host 调用均限定在安装实例作用域内：

- 存储键在插件键内部包含安装作用域（`instance:workspace:installation`），因为 Host 键空间不存在安装实例这一维度（参见 `main.py` 中的 `installation_scope`）。共享配置下，没有可信绑定的作用域会被拒绝，而非退回到共享键。
- `on_installation_revoked` 会从进程级缓存中删除该作用域的 `StickerStore` 和锁，从而释放被撤销安装实例占用的内存。
- `StickerStore` 锁按作用域对写操作进行串行化处理，因此同一安装实例的并发上传不会交错。

插件不会在进程全局维护贴纸列表。`list_stickers` 从插件存储读取带作用域的键并进行分页，因此进程重启后仍能恢复相同的贴纸目录。
