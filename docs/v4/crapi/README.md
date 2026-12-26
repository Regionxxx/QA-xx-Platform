# crAPI 本地 Trace 日志覆盖

这些文件用于 OWASP crAPI 的本地 Docker Compose 靶场，不会修改 crAPI 业务源码。

把本目录的四个配置文件复制到 crAPI 仓库的 `deploy/docker` 目录，然后使用：

```powershell
docker compose -f docker-compose.yml -f docker-compose.minimal.yml -f docker-compose.qa-trace.yml up -d
```

网关访问日志只保留请求元数据和 `X-QA-Trace-Id`，不会输出请求体中的密码、Token 或手机号。QA 平台的 `CRAPI_LOCAL` 日志来源会读取 `crapi-web` 和 `crapi-identity`，结束采集时按 trace 回查。

清理本地随机账号前执行：

```powershell
./cleanup-crapi-qa-users.ps1 -Confirm
```

脚本只匿名化 `qa-*@example.com` 账号，不删除关联记录，不修改历史 QA 运行证据。

## 在 QA 中查看真实流程

启动 QA 平台和 crAPI 后，打开平台的“真实靶场验收”页面。该页面读取 `CRAPI_LOCAL` 环境、V3 工作区、运行记录、容器日志关联、定时任务和性能报告。页面提供真实链路运行按钮，以及 JSON 和 JUnit 证据导出按钮。

建议按以下顺序验收：

1. 确认 `CRAPI_LOCAL` 指向 `http://127.0.0.1:8888`。
2. 在“测试用例设计”阶段查看注册、登录、Token 传递和商品查询节点。
3. 点击“运行真实链路”，等待 Run Snapshot 写入。
4. 选择运行记录，确认节点结果、trace、执行日志和导出文件。
5. 点击“运行日志关联”，确认开始与结束采集成对，并检查容器日志 trace 命中。
6. 从页面进入“定时巡检”和“性能压测”查看真实配置与报告。

未运行的定时任务或性能任务会显示为配置状态。页面不会把预留的 UI 自动化和移动端能力标记为通过。
