# 固定到达率业务负载验证

## 范围及环境

工作负载涵盖带签名的 HTTP Bot 入口、持久化多成员群组会话、Core 编排、源码树内的 SDK 和 Plugin Runtime、
LocalAgent、LangRAG、GeneralParsers、SQLite 运行/事件持久化以及真实 Docker Box 命令。
生成及嵌入使用确定性的环回服务。施加的用例组合为聊天 50%、Box 25%、RAG 25%。

开发主机运行 Ubuntu 22.04、Linux 5.15、Python 3.12.13 和 Docker 26.1.3，
有四个逻辑 CPU 及约 7.3 GiB RAM。测试服务的 CPU 配额为 150%，内存上限为 2 GiB。
Docker Box 容器单独观测，位于该服务的 cgroup 之外。主机已有工作负载共享该机器。
结果适用于这一资源范围和工作负载。

源码栈运行器安装从受测检出版本构建的插件，使用源码树内的 `langbot-plugin` 0.7.25
以及经过校验和验证的 `lbctl` v0.5.1。Provider 响应配置为延迟 0.6 秒。
每次 Box 运行执行两条命令。参考运行和递增负载运行每条命令休眠一秒；
最终并发持续负载运行每条命令休眠四秒。

观测到的 Box 镜像为 `python:3.12-alpine`，镜像 ID 为
`sha256:4076016aea5420e5c87eb52280edfc527ace1ce31dc1c9288b1cc4ef9a0e8905`，
仓库摘要为
`python@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89`。

## 实现

候选版本 `011980a7e27c27ea52c1615b9ee808032e3a90eb` 新增可选的固定到达率调度、
有界等待队列、逐到达请求的结果日志、到达和分派延迟、分用例的到达 P95 门槛、
自定义耐久阶段覆盖配置及执行预算覆盖配置。
后续候选版本 `af54fa513060cc011fae2fea8caf175e50f620ae` 新增经验证的 Box 命令持续时间设置，
为实际生成的测试激励计算指纹，加强对格式错误的配置文件的验证，
并使用实际子进程调用计数器覆盖独立 CLI 路径。

到达请求的数量平衡独立于成功响应延迟进行检查。
队列溢出、到达负载截止时间时过期以及会话阻塞均导致运行失败。
验收包括运行账本、历史/隔离、Provider 线路、Box 标识、资源增长及冷却队列检查。

## 复现

在准备就绪、可访问 Docker 的 Linux 开发主机上，从仓库根目录运行。
每个输出路径都必须是新路径。

```sh
export LAB_ROOT=/path/to/isolated-lab
export LBCTL=/path/to/lbctl
uv sync --dev --frozen --python 3.12
uv run --no-sync python -m unittest discover -s tools/tests -p 'test_*.py' -q

uv run --no-sync python -m tools.runners.regression_ci \
  --suite endurance --plugins plugins --lbctl "$LBCTL" \
  --output "$LAB_ROOT/runs/baseline"

uv run --no-sync python -m tools.runners.regression_ci \
  --suite endurance --plugins plugins --lbctl "$LBCTL" \
  --load-profile tools/profiles/arrival-ramp.json --budget-seconds 900 \
  --output "$LAB_ROOT/runs/arrival-ramp"

uv run --no-sync python -m tools.runners.regression_ci \
  --suite endurance --plugins plugins --lbctl "$LBCTL" \
  --load-profile tools/profiles/arrival-soak.json --budget-seconds 1200 \
  --output "$LAB_ROOT/runs/concurrent-soak"

uv run --no-sync python -m tools.runners.regression_ci \
  --suite scenarios --scenario-groups faults lifecycle --restart-services \
  --plugins plugins --lbctl "$LBCTL" --output "$LAB_ROOT/runs/recovery-contracts"
```

## 结果

最初的节奏控制基线从 Core `b05872e8` 开始，完成了 526 个请求，
所有业务检查、独立混合负载证据及资源恢复均通过。
在目标速率为 2 和 4 RPS 时，成功吞吐量约为 1.10 和 1.03 RPS。
完成的聊天/Box/RAG 请求数为 308/86/132。
这些数量表明较慢的 Box 会话降低了节奏控制负载下实际实现的用例占比。
此次运行提供新固定到达率实验的功能参考。

完整回归工具套件在 Linux 上通过了 **216 项测试**。
Ruff lint 和格式检查以及 `git diff --check` 均通过。
新增回归独立统计实际 HTTP 和 CLI 调用，覆盖队列溢出和截止时间过期，
保留群组轮次/历史语义，并拒绝不支持的选项。

固定到达率递增负载得到以下实测结果。每个已分派请求均完成并与持久化 AgentRun 匹配。
所有到达请求数量均对账一致，无未知结果或阻塞会话。

| 阶段 | 施加 RPS | 计划数 | 成功数 | 客户端队列丢弃 | 截止时间过期 | 到达 P95，聊天 / Box / RAG |
| --- | --- | --- | --- | --- | --- | --- |
| 基线 | 0.8 | 96 | 96 | 0 | 0 | 2.00 / 6.94 / 2.12 秒 |
| 压力 | 4 | 480 | 130 | 334 | 16 | 37.50 / 63.38 / 27.88 秒 |
| 恢复 | 0.8 | 96 | 96 | 0 | 0 | 2.18 / 6.97 / 2.19 秒 |

递增负载的压力阶段正确地未通过到达、吞吐量和延迟检查。
独立的混合业务判定器通过。等待队列达到了配置容量 16；
Core 采样查询队列峰值为四。每个阶段中四个 Core/Box 冷却队列均归零，
且资源增长保持在配置限制内。恢复阶段在压力后复用相同的 16 个会话，
恢复了低速率的延迟和交付。

最初的 15 分钟稳定运行完成 720/720 个请求，无到达损失、账本差异、
健康检查失败或资源阈值失败。聊天/Box/RAG 到达 P95 为 2.05/7.02/2.38 秒。
完整运行未通过独立 Box 并发断言：在 0.8 总体 RPS 下，Box 到达间隔为五秒，
其一秒命令窗口完全串行。该失败结果仍保存在 `runs/arrival-soak`。

后续将每条 Box 命令延长至四秒，同时保留施加的用例组合、速率、16 个群组、八个 worker
和所有验收断言。独立的实时 SQLite 事件查询确认不同 Box 主机名上的命令重叠。
工作负载记录的测试激励哈希也与实际生成的场景文件一致。

修正后的 15 分钟运行 **通过**，720/720 次到达均已分派并完成，
无丢弃/过期/未知结果，共 16 个会话、三个 Bot 和四个不同的复用 Box。
所有 720 个持久化 AgentRun 对账一致。
独立混合判定器确认 Box 工具事件窗口和生成 Provider 服务时间区间重叠。
聊天/Box/RAG 到达 P95 为 **2.09/13.33/2.94 秒**。
等待队列峰值为零，四个冷却队列均归零，资源检查通过。
Core 和 Plugin Runtime 的 RSS 增长分别为 26.60 和 20.18 MiB，均在各自 64 MiB 的限额内。
证据保存在 `runs/concurrent-soak`。

有限的故障/生命周期测试完成 **93/93 项检查**，所有阶段均通过，
包括模型故障/回退、工具和取消行为、会话生命周期、附件交付和检索。
受控的 Core 和 Plugin Runtime 重启检查也通过，四个预期 AgentRun 均对账一致。
测试命令启用了 `faults` 和 `lifecycle`，以及 `--restart-services`。

运行结束后，所有测试拥有的服务进程及 Docker Box 均已停止。
最终检查时，主机已有的 Console HTTP 端点仍能访问。

## 证据及解读

每次真实栈运行保留 `gate/gate.json`、`gate/suite/summary.json`、
解析后的配置文件、插件版本及哈希、请求/到达日志、进程和容器观测、
Provider 记录及服务日志。生成的凭据保留在运行的私有目录中。

从到达到完成的延迟包含客户端等待及运行账本验证。
其百分位统计总体由已分派结果构成。
未分派的到达请求单独报告，并始终导致验收失败。
Worker 限制及群组串行化可能制约分派。
需结合服务队列、CPU 使用及实际执行重叠情况解读瓶颈。

未经验证的范围包括真实模型回答质量、Provider 网络行为、公共 IM 交付、
E2B/nsjail 行为、PostgreSQL 多 Core 容量、日级耐久性及生产 SLO。
有限的恢复测试与混合负载分开，覆盖附件交付和注入的执行故障。
