# WeKnora 知识库

在 WeKnora 知识库中搜索、上传和删除文档。

在 WeKnora 的 Settings（设置）→ API Keys 中生成 API 密钥。打开现有知识库，从详情页 URL 中复制其 ID。在 LangBot 中使用此引擎创建知识库，输入 API URL、密钥和 ID，然后在聊天处理流水线中选择它。上传的文件在 WeKnora 完成解析后即可被检索。

如果使用共享 Docker 网络，请使用 WeKnora 服务名称而非 localhost：`http://weknora-app:8080/api/v1`。
