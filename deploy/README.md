# Deployment & CI/CD

## V4 · Docker Compose 本地部署

在仓库根目录操作，先复制 `.env.example` 为 `.env`。保留已有配置。为 `QA_JWT_SECRET_KEY` 生成独立随机值，设置 `QA_INIT_ADMIN_USERNAME` 和强密码 `QA_INIT_ADMIN_PASSWORD`。不要沿用示例值或提交配置文件。

```sh
docker compose --env-file .env -f deploy/docker-compose.yml config --quiet
docker compose --env-file .env -f deploy/docker-compose.yml up -d --build
docker compose --env-file .env -f deploy/docker-compose.yml ps
```

后端健康后访问 [前端](http://127.0.0.1:8080)、[健康检查](http://127.0.0.1:8000/health) 或 [接口文档](http://127.0.0.1:8000/docs)。初始管理员用于新库。默认使用 SQLite，数据和截图分别保存在 qa_data 与 qa_screenshots 卷。当前配置发布 8080 和 8000 端口，请在隔离环境使用。

停止时执行 `docker compose --env-file .env -f deploy/docker-compose.yml down`，保留卷。升级前备份卷与环境配置，参见[安装与回退](../docs/v4/README.md)。外部 MySQL 和实际容器采集尚待联调。

## CI/CD 质量门禁接口

流水线可通过 `POST /api/v1/ci/gate` 触发指定套件回归，若通过率低于 `min_pass_rate` 将返回 `HTTP 422` 自动阻断发布。

## v2.0 部署说明

- 重新构建前端镜像，以包含 /test-cases、/defects 及 v2.0 静态资源；
- 启动后端时 init_db 自动创建 workspace_catalogs 与内置演示业务表（SQLite），v1 数据表不受影响；
- 外部 MySQL / PostgreSQL / DM8 的 SQL 落库校验连接器尚未接入，本版本 SQL 校验针对内置演示 SQLite 表；生产部署前请阅读 [v1.0 → v2.0 升级说明](../docs/06-v1-to-v2-upgrade.md) 与 [CHANGELOG](../CHANGELOG.md) 的已知边界；
- 升级前建议备份数据库；更多迁移步骤见升级说明第 7 节。
