# Pipeline 单元测试说明

测试目录布局和工具命令参见 [LangBot 质量工具](../tools/README.md)。工作流选择及所需集成验证证据参见[跨组件验收](CROSS_COMPONENT_TESTING.md#ci-tiers-and-evidence)。

初版 Pipeline 测试套件加入了模拟 Application 工厂，以及可复用的 Session、Conversation、Model、Adapter 和 Query 夹具。目前的 Pipeline 单元测试和夹具位于 [tests/unit_tests/pipeline](../tests/unit_tests/pipeline/)。

<a id="coverage-in-the-initial-suite"></a>

## 初版套件的覆盖范围

该套件覆盖会话访问规则、限流许可的获取和释放、预处理与变量配置、回复引用、群聊响应规则，以及 Pipeline 管理器的增删改查。

<a id="fixture-design"></a>

## 测试夹具设计

共享夹具预先加载 PipelineManager，以避免 pytest 独立收集阶段测试时通过 Application 发生循环导入。如果阶段将 Query 对象传给 Pydantic 进行验证，请使用真实的 Query 对象。[Pipeline 测试夹具](../tests/unit_tests/pipeline/conftest.py)

<a id="run-the-pipeline-tests"></a>

## 运行 Pipeline 测试

```sh
uv run pytest tests/unit_tests/pipeline -q
uv run pytest tests/unit_tests/pipeline --cov=langbot.pkg.pipeline --cov-report=html
```
