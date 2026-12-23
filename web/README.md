# 调试 LangBot 前端

更多信息请参阅[开发指南](https://langbot.app/docs/en/develop/dev-config)。

<a id="tests"></a>

## 测试

在不启动后端进程的情况下运行前端冒烟测试：

```bash
pnpm test:e2e
```

Playwright 测试套件会启动 Vite，并模拟 LangBot 后端与 Space API。
