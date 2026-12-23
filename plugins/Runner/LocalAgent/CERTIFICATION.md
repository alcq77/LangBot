# LocalAgent 共享运行时候选版本

版本 0.2.1 面向 `langbot-plugin>=0.7.4,<0.8`，并声明
`shared-runtime-v1`。此声明**不是证书**。发布、独立的确切制品审核、签名与真实运行验收仍是互相独立的准入环节。

## 状态与权限审核

- `LocalAgentPlugin.initialize()` 不保留安装配置、凭据、会话缓存或后台任务。
  默认 Runner 每次运行时创建自己的 API、组装器、上下文预算、Box 绑定、用量跟踪器及控制检查。
- `get_run_api(ctx)` 与 SDK 绑定的 `ctx` 辅助方法携带运行资源权限及可信的 RPC 安装信封。
  模型、工具、RAG、历史记录、引导、状态与 Box 操作均使用 Host API；本插件不构造服务商密钥或直接服务商客户端。
  配置资源 ID 并不会授予该资源访问权限。
- 压缩检查点是 Host 所有的会话状态。该状态及服务商凭据的隔离依赖 Host 的安装/运行权限，
  而非全局唯一的用户提供会话 ID 或 Box 复用键。
- 不存在插件拥有的持久文件系统状态。`{global}` Box 复用键表示在 Host 授权范围内复用，而非进程全局沙箱。
- 取消与截止时间会终止本地调用。取消 RPC 等待者**不能证明**远端 Host/服务商工作已取消或回滚。
  测试显式释放模拟的远程模型操作。

本次修复使依赖与准入契约一致，并补充范围隔离回归覆盖。
它不声称此前复现了租户数据泄露，也不对现有调用局部算法引入不必要的修改。

## 验证

在本插件目录使用实际的 0.7.4 解释器执行：

```sh
python -m pytest tests -q
```

`tests/test_shared_runtime.py` 使用真实 SDK 发现、控制器初始化、Runner 调度、授权代理及双向回环 WebSocket RPC。
一个真实组件对象并发处理不同的安装信封。
有界模拟 Host 按对应运行的所有者检查每个回调信封。
测试刻意使用相同的模型、会话、工具及状态键标识符：

- 不同的提示词、配置、推理设置、Host 选择的合成凭据及输出；
- 重叠的流式/非流式模型及工具调用，以及限定范围的 RAG；
- 真实插件压缩状态写入及后续限定范围的读回；
- 缺失模型授权/操作权限、未授权工具及知识库；
- 一个安装发生历史记录/模型故障、协作式取消或达到截止时间，同时另一个安装继续完成，之后同一组件仍能正常复用；
- Box 获取、绑定、导出和自动及显式文件回复两条路径，以及 Box 不可用时的隔离。

`tests/test_shared_release.py` 检查真实 SDK
`PluginDependencyEnvironmentStore` 通过 SDK 的**直接 OSS 安装器**在一次性目录中准备依赖与读回缓存。
它不会修改 Runtime 虚拟环境，也不会以 SDK 桩代码替代真实 SDK。

使用官方 CLI 在此目录构建一次，然后保留原始制品字节：

```sh
python -m langbot_plugin.cli.__init__ build -o /absolute/external/candidate-directory
```

在仓库中验证冻结的软件包：

```sh
python Runner/certification-tests/verify_localagent_candidate.py \
  --package /absolute/external/candidate-directory/langbot-team-LocalAgent-0.2.1.lbpkg \
  --evidence /absolute/external/new-evidence-directory
```

验证器要求已提交且干净的插件源码，对照 Git 校验归档中的每一项（仅重新生成 SDK 序列化的 manifest），验证已安装 SDK 发行包 RECORD，使用
`PluginArtifactStore` 安装确切归档，准备或复用其依赖环境且不通过重复安装 SDK 将原 SDK 遮蔽，并在全新 Python 进程中从只读解包目录运行已打包测试集。记录散列值、命令及结果。

## 限制

Host、模型、存储、凭据及 Box 响应为测试数据，并非真实上游服务响应。
这些测试不属于 Core 数据库/RLS 验收、实际多 Workspace 安装、操作系统工作进程监督程序/nsjail 强制执行、真实 Box 文件系统执行或真实服务商请求。
它们不会绕过证书准入。最终真实运行与签名属于发布负责人职责。
