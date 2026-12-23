# QWeather

使用 QWeather API 显示天气信息的 [LangBot](https://github.com/langbot-app/langbot) 插件。

代码改编自 [nonebot-plugin-heweather](https://github.com/kexue-z/nonebot-plugin-heweather)。

<a id="features"></a>

## 功能

- 以文本形式显示天气信息
- 支持 QWeather API（免费、标准、商业订阅）
- 显示当前天气、空气质量、天气预报、预警及日出日落时间
- 支持多日预报

<a id="configuration"></a>

## 配置

使用本插件前，需要：

1. 在 [QWeather](https://dev.qweather.com/) 注册并获取 API 密钥
2. 在 LangBot WebUI 中配置插件：
   - **QWeather API Key**：你的 QWeather API 密钥
   - **API Type**：选择订阅类型（Free/Standard/Commercial，即免费/标准/商业）

<a id="usage"></a>

## 使用方法

发送以下命令获取天气信息：

```
!weather <city_name>
```

<a id="example-output"></a>

## 输出示例

```
📍 北京 天气信息

🌡️ 当前天气
  温度: 15°C
  天气: 晴
  风向: 北风 3级
  湿度: 45%
  能见度: 10km

💨 空气质量
  AQI: 50 (优)
  PM2.5: 12

📅 未来3天预报
  2025-01-15: 晴 5~18°C
  2025-01-16: 多云 3~16°C
  2025-01-17: 阴 2~14°C

🌅 日出日落
  日出: 07:30
  日落: 17:45
```
