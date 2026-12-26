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
