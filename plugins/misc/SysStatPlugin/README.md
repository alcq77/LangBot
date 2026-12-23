# SysStatPlugin

用于查看 CPU、内存和磁盘使用情况等系统状态的 [LangBot](https://github.com/langbot-app/langbot) 插件。

灵感来自 [sysstatqcbot](https://github.com/Soulter/sysstatqcbot)。

<a id="features"></a>

## 功能

- 查看当前进程的内存占用
- 查看系统内存信息（总量、已用、空闲、使用率）
- 查看 CPU 信息（用户态时间、系统态时间、空闲时间、使用率）
- 查看 CPU 核心数和频率
- 查看磁盘使用信息

<a id="usage"></a>

## 使用方法

向机器人发送以下命令之一：

```
!sysstat
```

机器人会回复当前系统状态信息。

<a id="example-output"></a>

## 输出示例

```
====系统状态====
进程内存占用: 245.32MB
总内存: 16384.00MB
已用内存: 8192.50MB
空闲内存: 8191.50MB
内存使用率: 50.00%
用户态CPU时间: 1234.56秒
系统态CPU时间: 567.89秒
空闲CPU时间: 12345.67秒
CPU使用率: 25.50%
CPU逻辑核心数: 8
CPU物理核心数: 4
CPU当前频率: 2400.00MHz
总磁盘空间: 256.00GB
已用磁盘空间: 128.50GB
空闲磁盘空间: 127.50GB
磁盘使用率: 50.20%
============
```
