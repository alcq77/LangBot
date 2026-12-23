# 编码 Runner 共享工作进程候选版本

此处仅涵盖 ACPAgentRunner、ClaudeCodeAgent 和 CodexAgent。修订后的 b5 拓扑为每个安装一个 nsjail 进程，
具有私有 home/tmp/data、只读代码、净化的环境以及共享网络。
原生工作进程的子进程使用工作进程策略，而非 Box 配额。
历史 RED 复现器保留为 `historical_coding_runner_shared_blockers.py`，排除在常规发现之外；
其五项过度泛化的断言不计作通过测试。

## 可重复检查

从 `plugins/` 运行，使用与候选版本匹配的已安装 SDK wheel：

```
$PYTHON -m pytest Runner/certification-tests/test_coding_native_lifecycle.py -q
$PYTHON Runner/certification-tests/verify_coding_candidates.py --evidence /absolute/fresh/outside-repo
CODING_RUNNER_SOURCE_ROOT=/absolute/fresh/outside-repo/extracted $PYTHON -m pytest Runner/certification-tests/test_coding_native_lifecycle.py -q
```

构建脚本要求干净且已提交的源码树，从外部 Git 归档暂存目录使用已安装的 `lbp` 构建，
记录归档包和成员哈希，验证已安装 SDK RECORD，准备真实依赖，检查缓存以及不存在影子 SDK，
然后对每个确切解压目录执行发现流程和真实 SDK WebSocket RPC。
RPC 探测中的 CLI/模型回复标明为本地协议测试数据，而非服务商调用。冻结归档包仍未签名。

进程隔离测试启动**两个真实独立的 Python 工作进程**，
使用私有临时 HOME/TMP/data 根目录及空继承环境，并共享 TCP 回环连接。
它证明监听器/令牌隔离、相同显示/会话 ID 的处理及独立取消。
它**不**实现或认证 nsjail 挂载、cgroup、内核逃逸防护、生产准入或真实工作区隔离。
实际 b5 nsjail 拓扑单独记录于权威 topology-reassessment.md/.json 证据中。

同安装测试另行使用一个 Runner、两个 Agent 配置、一个插件配置监听器及不同守护进程 ID。
原生测试通过全部三个内置客户端运行真实 Python 子进程/进程组；
服务商二进制程序、凭据、外部 SSH 会话、真实服务商回复及两个工作区验收仍为发布/运维门禁。
现有审批/引导/MCP 和多模态/继续执行协议测试套件也必须持续通过。

SDK 负责编码中继、进程生命周期及轮次循环。
从 `sdk/` 运行
`uv run pytest tests/api/test_coding_relay*.py tests/api/test_runtime_support.py tests/api/test_agent_steering.py`。
每个用户守护进程应与其 SDK 一同升级。

此候选工作不包括修改 Core/已安装 SDK、发布、证书、签名或强制安装。
任何共享运行时发布声明前，仍需对确切摘要进行独立审查和正常签名。
