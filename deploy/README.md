# Deployment & CI/CD

## Linux / Docker Compose 一键部署

在任意已安装 Docker 的 Linux / macOS / Windows 机器上，进入 `deploy/` 目录执行：

```bash
docker compose up -d --build
```

启动后访问：
- 前端平台：`http://<server-ip>:8080`
- 后端 Swagger：`http://<server-ip>:8000/docs`

如需切换生产 MySQL 8.0，只需设置环境变量：
```bash
export QA_DATABASE_URL="mysql+aiomysql://user:password@mysql-host:3306/qa_platform"
```

## CI/CD 质量门禁接口

流水线可通过 `POST /api/v1/ci/gate` 触发指定套件回归，若通过率低于 `min_pass_rate` 将返回 `HTTP 422` 自动阻断发布。

## v2.0 部署说明

- 重新构建前端镜像，以包含 /test-cases、/defects 及 v2.0 静态资源；
- 启动后端时 init_db 自动创建 workspace_catalogs 与内置演示业务表（SQLite），v1 数据表不受影响；
- 外部 MySQL / PostgreSQL / DM8 的 SQL 落库校验连接器尚未接入，本版本 SQL 校验针对内置演示 SQLite 表；生产部署前请阅读 [v1.0 → v2.0 升级说明](../docs/06-v1-to-v2-upgrade.md) 与 [CHANGELOG](../CHANGELOG.md) 的已知边界；
- 升级前建议备份数据库；更多迁移步骤见升级说明第 7 节。
