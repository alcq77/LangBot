# 真实工作区沙箱检查

在 Linux 上使用项目 Python 环境，从仓库根目录运行。
[测试模块](../../tests/integration/api/test_workspace_sandbox_live.py) 使用工作区 API、Box RPC 客户端及真实后端。
若两个显式启用选项均未设置，全部 13 个用例都会跳过。

## 每日 Docker 检查

使用启用了绑定挂载、CPU、内存和 PID 限制的本地 Docker 守护进程。
预加载 `python:3.12-alpine`，或将 `LANGBOT_WORKSPACE_TEST_IMAGE` 设为其本地镜像标签。

```sh
unset LANGBOT_LIVE_WORKSPACE_BACKENDS
LANGBOT_DAILY_DOCKER_LIMITS=1 python -m pytest -q \
  'tests/integration/api/test_workspace_sandbox_live.py::test_live_workspace_limits_snapshot_capacity_timeout_and_kernel[docker]'
```

预期通过一项。检查 Docker 实际容器配置、策略改变后的容量、原任务限制、新会话超时及空闲清理。
无须 E2B 凭据或 nsjail 配置。控制器与命令通过测试自有临时挂载中的标记实现同步。
文件 RPC 会在相同会话锁上排队，等待正在运行的命令结束。

## 专门的三后端运行

预留隔离测试环境并串行执行。除 Docker 外，还需提供：

- 安装 nsjail，将 `LANGBOT_NSJAIL_CGROUP_V1_PARENT` 设置为一个空的、已委托控制权的 cgroup v1 父级，
  用于 CPU、内存（含 memsw）及 PID 限制。
- 从测试环境注入 `E2B_API_URL`、`E2B_SANDBOX_URL` 及 `E2B_API_KEY`。
  运行前确认两个端点均属于预期的自托管服务商。使用具有 `base` 模板的专用测试租户，
  支持 16 个并发沙箱及关闭互联网访问。
  保存/检查用例预期不支持模板检查，而显式验证在临时沙箱中执行。
- 记录已安装 E2B 版本，并确认服务商实现创建、列表、详情、连接及删除路由。
  绝不要为绕过失败的离线验证而开启互联网访问。

```sh
unset LANGBOT_DAILY_DOCKER_LIMITS
LANGBOT_LIVE_WORKSPACE_BACKENDS=1 python -m pytest -q -rs \
  tests/integration/api/test_workspace_sandbox_live.py
```

预期 13 项通过。其中 7 项在旧任务运行期间切换后端或刷新 E2B，3 项检查 2、8 和 16 个并发沙箱的隔离，
1 项区分保存配置与显式验证，2 项验证 Docker 和 nsjail 限制。跳过的用例表示对应行为尚未验证。

每次运行前后比较租户沙箱列表、测试容器及 cgroup 子级。
如有残留资源，应停止并在清理前确认归属。原始日志和测试报告应保持私有。
