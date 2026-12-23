# 共享运行时

LeadCapture 声明 `shared-runtime-v1` 和 `stateless-v1`。EventListener 不保留调用数据；它只在事件调用期间读取配置和安装绑定。

状态记录以 `instance_uuid:workspace_uuid:installation_uuid`、机器人 UUID 和用户 ID 为键，每位客户对应一条记录（`asked` 或 `captured`，以及邮件投递状态）。没有绑定的共享工作进程拒绝访问存储；独占部署采用独占作用域。每个安装实例持有一个进程内锁，对判断、联系信息采集和邮件发送进行串行化处理，确保每位客户最多被询问一次。撤销授权时仅删除受影响的锁。不创建后台任务：判断在 `NormalMessageResponded` 内执行，采集和邮件发送在 `PersonMessageReceived` 内执行；失败的邮件仅在同一客户后续事件到来时重试。
