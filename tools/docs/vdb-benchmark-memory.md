# 在本地上传及 RAG 摄入期间测量 Core 和插件内存

使用运行工作负载的同一套可丢弃本地 Core/Runtime 部署。
不同进程命名空间或服务停止后测得的结果无法证明工作负载的 RSS 或是否发生 OOM kill。

采样器分别记录每个自有进程及发现的后代进程。
**Core** 行代表直接进程，包括嵌入式 Chroma、Core 的 HTTP 和 Artifact 处理及其他进程内分配。
无法仅凭 RSS 将其归因到单个组件。
**Runtime** 根进程和采样的后代 worker 分开记录。
RSS 树的求和会重复统计共享页；可选 PSS 提供按比例的归因，
且仅在内核允许读取相应 `smaps_rollup` 时可用。
工具不会对各角色求和并将结果标记为去重内存。

## 测量和限制

- 夹具设置后使用每用例安静基线，接着进行仅上传或实际 RAG 摄入、
  保留制品/索引的安静时段及清理后的安静时段。新运行中先分别调整字节量和并发量，再组合两者。
  文件字节量必须低于 10 MiB multipart 请求上限，解析器输出预算作为独立限制处理。
- `memory-samples.jsonl` 包含同一命名空间的进程测量和样本单调时钟采集区间。
  `memory-summary.json` 将完全位于独立计时的工作负载窗口内的样本分组，并包含样本数量及缺失阶段。
  若短暂上传或入队快于采样频率，不要将缺少样本等同于没有内存分配。
  无法获得独立边界时，应如实标记组合解析/索引窗口。
- 直接 RSS 峰值为采样结果，不是精确最大值。内核的 `VmHWM` 是进程生命周期的最高水位，
  不会在阶段间重置，也不是每用例连续计数器。
  阶段间的增长值是有用的补充证据；HWM 不变不能排除较小的短暂峰值。
- 单独报告空闲后或清理后的 RSS。RSS 保持高于基线本身不能证明泄漏；
  分配器 arena、内存映射、保留缓存及异步工作都可能使页面驻留。
- 主机的 `MemAvailable` 以及 cgroup-v2 的 `memory.current`、`memory.max` 和 OOM 事件增量均为可选项。
  无法访问控制组、计数器缺失或范围未知会产生未知结果，而不是零。
  即使计数增加也仅证明共享 cgroup 中发生了 kill。
  在将 OOM 归因于 Core 之前，应结合进程生命周期及应用/启动器证据。
  进程在测试的资源范围内存活，并不能确定 OOM 阈值。

复用测试工具时，仅采样该启动器创建的进程 ID：

```python
with MemorySampler(
    result_directory / 'memory',
    roots={'core': core.pid, 'runtime': runtime.pid},
    stage_events=result_directory / 'result' / 'stages.jsonl',
) as sampler:
    sampler.mark('baseline')
    if not sampler.wait_for_samples('baseline'):
        raise RuntimeError('Owned Core/Runtime memory baseline not observed')
    sampler.mark('benchmark')
    run_owned_workload()
    sampler.mark('recovery')
    sampler.wait_for_samples('recovery')
```

使用已刷新的 JSON Lines 事件，形式为
`{"stage":"case:upload","event":"start","monotonic_ns":123}`，以及工作负载的配对
`"end"` 记录。在同一部署中使用 `time.monotonic_ns()` 记录这些事件。
在采样器完成报告之前，保持 Core 和 Runtime 进程存活。

## 运行此内存工作负载

复用[公开检索设置和 wheelhouse](vdb-benchmark-public.md#setup-and-run)。
启动器首次使用时下载并验证固定版本、150 MiB 的
[Salesforce WikiText-103 原始训练分片](https://huggingface.co/datasets/Salesforce/wikitext)
（CC BY-SA；见数据集来源）。在所请求的外部输出目录下生成尺寸准确、互不重叠的 UTF-8 窗口，
并在工作负载之前计算哈希。设置 `--asset-cache` 以复用经过验证的输入缓存；
绝不要提交源分片、处理后的输入或生成证据。

```bash
uv run --no-sync python -m tools.runners.vdb_benchmark_local --suite rss \
  --profile tools/profiles/vdb-upload-memory-public.json \
  --plugin-wheelhouse "$QA_ROOT/wheels" --output "$QA_ROOT/vdb-upload-rss" \
  --memory-mapping-every 5 --trial-timeout 1800
```

使用 `vdb-upload-memory-public-probe.json` 对存储、所有权和采样进行预检。
完整配置串行发送真实 8 MiB TEXT 用例，并以四个在途 HTTP 请求并发发送；
独立地索引四个 512 KiB 或 2 MiB TXT 文件，带四个未完成的任务生命周期。
2 MiB 并发用例在清理后于同一 Core 重复。

文件大小读取回验确认实际接受的字节量，而非仅请求的字节量。
RAG 索引使用 2,048 字符的分块大小（无重叠）及确定性嵌入；
验证已完成的文件回执，并统计实际持久化 Chroma 向量。
清理在删除知识库前通过文档 API 移除自有文件，并独立检查无索引向量残留。
此顺序不能证明仅删除知识库就会移除底层向量。
索引阶段包括入队、解析、嵌入和 upsert。
这些为闭环用例，不保证在不同格式、向量规模、并发或容器限额下的结果。

上传及内存结果分别报告。第一个用例之前开始采样；
子进程发出每用例安静基线、上传、摄入、保留空闲及清理后空闲窗口。
除非可读取资源限额和 OOM 计数器，否则成功用例只代表进程在此次运行中存活，
不代表某个容器限额安全。主机余量不足时中止，而非故意强制触发 OOM。

## 可选映射归因

要检查采样驻留集的构成，可选择以低于基本 RSS 测量的频率读取详细 Linux `smaps`。
例如，`MemorySampler(..., mapping_every=5, chroma_dir=owned_data_dir / 'chroma')`
每五个普通 tick 对 Core 和 Runtime（及其观测到的后代）读取一次详细样本。
普通采样默认不读取详细 `smaps`。
跟踪仅包括汇总数量，不包括单个映射名称、内存地址或所配置的 Chroma 目录路径。

每个映射只计入一个类别：命名堆、命名栈、其他匿名映射、共享内存、
自有 Chroma 路径下的显式文件、共享库、其他私有/共享文件映射、内核特殊映射，
或未分类。检查各阶段的 `mapping_attribution` 以了解覆盖情况、峰值和最终的
**采样映射**构成及相对实际安静基线样本的类别增量。
详细样本峰值可能与更频繁观测的进程 RSS 峰值不同时出现。
短暂阶段或无法访问 `smaps` 时无法确定类别大小。

这些是**映射类别，而非分配所有者**。
内核的 `Anonymous` 字段是独立的逐映射后备计数器，
还可能包含文件映射中的匿名写时复制页。不可与 RSS 类别相加。
Chroma 文件仅统计配置目录下的命名文件映射，不代表全部 Chroma 内存。
匿名 RSS 可能包括 Python、Chroma 原生分配器、SQLite 临时空间、解析器缓冲区及其他分配；
大的匿名类别并不能确定负责的组件。`smaps` RSS 与 `status` RSS 分别采集，
小的带符号差值不能证明存在未分类分配。

## 可选原生分配诊断

Memray 应与普通 RSS 及计时实验分开运行。
它采样分配调用栈而非映射标签，引入开销，
其原生分配最高水位**并不等于**进程 RSS 峰值。
在 QA 环境安装 Memray（或通过 `--memray-site` 传入隔离的官方 wheel 安装）。
使用新的输出目录：

```bash
uv pip install 'memray==1.19.1'
uv run --no-sync python -m tools.runners.vdb_benchmark_local --suite rss \
  --profile tools/profiles/vdb-upload-memory-public-probe.json \
  --plugin-wheelhouse "$QA_ROOT/wheels" --output "$QA_ROOT/native-rss" \
  --core-memray --memory-mapping-every 5 --trial-timeout 1800

uv run --no-sync python -m tools.runners.vdb_benchmark_memray_report \
  --input "$QA_ROOT/native-rss/01-chroma/core-allocations.bin" \
  --output "$QA_ROOT/native-rss-peak.json"
```

启动器仅为 Core 调用 `memray run --aggregate --native`。
原始跟踪保留在 Git 之外；原生调用栈路径可能暴露本地文件系统结构。
发布汇总类别数量，而非帧或本地路径。
