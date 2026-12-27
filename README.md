# QA-xx-Platform · V4.0.0

[![Linux CI · main](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml?query=branch%3Amain) · [下载正式版](https://github.com/Regionxxx/QA-xx-Platform/releases/tag/v4.0.0) · [发布清单](docs/v4/release-checklist.md) · [安装与回退](docs/v4/README.md) · [产品开发日志](docs/08-product-development-log.md)

从一笔订单追到一次失败。把注册、实名、订阅和支付连成流程，批量执行后按订单号核对日志，把请求、响应和核验结论留给处理缺陷的人。

![会员订阅的两行数据均已通过，画布展示权益过期和领券支付两条分支](docs/images/v4-workbench.png)

> 截图来自 `main` 的独立演示库，使用合成数据。标签 `v4.0.0` 和原始 ZIP 保留发版时的界面。要使用改进后的用例筛选布局，请从主干构建。

## 用 Docker Compose 启动

在仓库根目录将 `.env.example` 复制为 `.env`，已有配置请保留。将 `QA_JWT_SECRET_KEY` 和 `QA_INIT_ADMIN_PASSWORD` 换成独立的随机密钥和管理员密码，确认 `QA_INIT_ADMIN_USERNAME` 后执行

```sh
docker compose --env-file .env -f deploy/docker-compose.yml up -d --build
```

打开 [平台](http://127.0.0.1:8080)，首次在空库使用配置的管理员账号登录。可通过 [健康检查](http://127.0.0.1:8000/health) 查看服务状态。演示项目需单独准备，详见[部署说明](deploy/README.md)和[独立演示库步骤](docs/v3/v3.1/03-implementation-notes.md#从空库复现)。

## 一次测试的数据流

```mermaid
flowchart LR
  A["Vue 3 工作台"] --> B["Nginx · 8080"]
  B -->|/api/| C["FastAPI · 8000"]
  C --> D["接口编排与数据驱动"]
  D --> E["业务接口"]
  E -->|响应与断言| D
  D -->|运行结果| C
  C --> F["SQLite · 用例、日志快照、缺陷证据"]
  C --> G["Playwright 执行器"]
  G --> H["截图卷"]
```

## 真实 crAPI 靶场演示

V4.2 提供一条可复现的真实 HTTP 验收链路。启动本地 crAPI 后，在平台进入“真实靶场验收”页面，可以看到官方 OpenAPI 资产、注册登录与 Token 传递用例、V3 DAG 运行、trace 日志关联、Run Snapshot 导出、定时回归配置和真实性能报告。页面中的状态来自平台 API 和已保存运行记录，未执行项会明确显示为已配置或待执行。

```text
crAPI Docker Compose → CRAPI_LOCAL → V3 用例设计 → DAG 编排执行
                              ↓              ↓
                       容器 trace 日志 ← Run Snapshot / JUnit
                              ↓
                    定时回归配置 + 性能任务报告
```

详细的验收步骤和安全边界见 [真实靶场可视化验收闭环](docs/v4/crapi/real-test-flow.md) 与 [crAPI 本地靶场基础验收](docs/v4/testbed-crapi-acceptance.md)。

### 从业务模块定位用例

选择「会员中心 → 账户与实名」，即可查看两条用例的当前结论与最近自动化结果。点击路径上的 × 可单独移除模块筛选。

![账户与实名的两条用例，筛选栏与分页底部对齐](docs/images/v4-cases.png)

### 从日报复核进度

按日期、模块或人员查看完成情况并导出日报。模拟运行单独显示，不计入真实执行统计。

![测试日报的完成进度、结果分布及模拟记录入口](docs/images/v4-daily.png)

## 验证与边界

Linux CI 在 Ubuntu 24.04 上使用 Python 3.11 和 Node.js 20，执行后端与引擎测试、前端类型检查和生产构建。真实容器日志、外部数据库和多进程采集仍需单独联调。

[更新记录](CHANGELOG.md) · [历史文档](docs/v3/README.md) · [MIT 许可](LICENSE)

![crAPI 真实靶场验收页面，展示接口资产、用例、编排、日志、定时、性能和证据七步流程](docs/images/v4-crapi-real-flow.png)
