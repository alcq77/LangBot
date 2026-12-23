# 代理设置

GitHub OAuth、软件包安装、模型提供方测试或外部 API 调用超时时，使用本参考文档。

先读取 `skills/.env` 中的默认设置。

<a id="standard-local-proxy"></a>

## 标准本地代理

```bash
export HTTP_PROXY="$LANGBOT_PROXY_HTTP"
export HTTPS_PROXY="$LANGBOT_PROXY_HTTP"
export ALL_PROXY="$LANGBOT_PROXY_SOCKS"
export http_proxy="$LANGBOT_PROXY_HTTP"
export https_proxy="$LANGBOT_PROXY_HTTP"
export all_proxy="$LANGBOT_PROXY_SOCKS"
export NO_PROXY="$LANGBOT_NO_PROXY"
export no_proxy="$LANGBOT_NO_PROXY"
```

<a id="rule"></a>

## 规则

保持大写和小写代理变量一致。不同库读取的变量名称可能不同。

<a id="checks"></a>

## 检查

```bash
env | rg -i '^(http|https|all|no)_?proxy='
curl -I --max-time 8 --proxy "$LANGBOT_PROXY_SOCKS" https://github.com
curl -I --max-time 3 "$LANGBOT_BACKEND_URL"
```
