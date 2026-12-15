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
