# QA-xx-Platform

> 一站式**全链路质量效能平台**（接口自动化 + Playwright UI 自动化 + 高并发性能压测 + 定时巡检告警 + CI/CD 质量门禁 + 4 角色 RBAC），基于 **FastAPI + Vue 3 + Pytest** 构建，支持 **Docker 一键部署** 与本地零外部依赖启动。

[![Linux CI](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.8%2B%20%7C%203.11-blue)
![Vue](https://img.shields.io/badge/Vue-3.5%20%2B%20Element%20Plus-42b883)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 界面实机预览

**V3.1 自动化编排工作台**　[查看对应源码](https://github.com/Regionxxx/QA-xx-Platform/tree/release/v3.1) · [体验指南](https://github.com/Regionxxx/QA-xx-Platform/blob/release/v3.1/docs/v3/v3.1/README.md)

[![会员订阅全链路的八个接口节点、并行分支与运行日志](./docs/images/v31-workbench.png)](./docs/images/v31-workbench.png)

这条会员订阅用例跑通了两组数据。注册、实名、订阅之后，一条分支验证过期后能否拒绝使用权益，另一条发券并支付，最后汇合回查订单。

### 用例库 · 从业务场景进入编排

![用例库中的模块、优先级、最近执行结果与编排入口](./docs/images/v31-cases.png)

### 测试日报 · 从完成率追到失败与阻塞

![深色模式下的测试日报，展示进度、结果分布与待复测用例](./docs/images/v31-report.png)

以上截图来自 `release/v3.1` 的本地演示项目。默认分支 `main` 仍为 V2，安装步骤和界面见下方。

<details>
<summary>展开查看 V2 界面 · 工作台、接口自动化、Playwright 报告</summary>

### 1. 暗黑模式工作台看板（一键导入演示工程 + ECharts 双图自适应）
![暗黑模式工作台看板](./docs/images/dashboard-dark.png)

### 2. 亮色模式 · 接口可视化断言/提取器与数据驱动编排
![接口可视化断言与数据驱动编排](./docs/images/api-visual-builder.png)

### 3. Playwright UI 自动化 · 关键字步骤明细与鉴权内联截图
![Playwright UI 自动化执行报告与截图](./docs/images/ui-playwright-report.png)

</details>

---

## 核心特性

| 模块 | 已实现能力 |
| :--- | :--- |
| **工作台质量看板** | 支持「当前项目 / 全部项目」视图一键切换、**一键导入全链路演示工程**、5 卡等宽 KPI 指标、ECharts 暗黑模式自适应双图 |
| **接口自动化测试** | Pytest + httpx 执行引擎、`{{var}}` 模板变量与 **`{{$uuid}}` / `{{$timestamp}}` / `{{$random_int}}` 动态内置函数**、**单用例多组参数化数据驱动 (`dataset`)**、JSONPath/Header/正则提取、可视化断言表单、**Swagger/OpenAPI 一键导入**、三层作用域隔离的个人调试变量池 |
| **UI 自动化测试** | Playwright 关键字步骤编排（9 种动作）、自动复用系统浏览器或 Linux 无头 Chromium、**失败自动全页截图**与鉴权预览、内置 HTML 演示靶场 |
| **性能压测中心** | 异步高并发压测引擎（1~200 并发）、RPS / Avg / P50 / P95 / P99 / 错误率实时采集、ECharts 双轴曲线、**一键导出标准 Locust 脚本** |
| **定时巡检与告警** | APScheduler 5 位 Cron 调度、启停控制、失败自动重跑（0~3 次）、钉钉 / 企业微信 / 飞书 / 自定义 Webhook 告警与连通性测试 |
| **CI/CD 质量门禁** | 开放 `POST /api/v1/ci/gate` 接口，通过率低于阈值返回 `HTTP 422` 自动阻断发布；配套 GitHub Actions Ubuntu Linux 自动 CI |
| **企业级安全与 RBAC** | 4 角色权限体系（`admin / sdet / tester / viewer`）、越权 `403` 拦截、环境变量预置初始管理员、`QA_ENV=prod` 强密钥校验、可开关 SSRF 出站防护、报告敏感请求头自动脱敏 |
| **现代研发效能 UI** | 亮 / 暗双主题无缝切换、可折叠分组侧边栏、Element Plus 全站中文化、SaaS 分屏登录页 |

---

## 快速开始

### 方式一：Docker Compose 一键部署（推荐，Linux / macOS / Windows 通用）

```bash
git clone https://github.com/Regionxxx/QA-xx-Platform.git
cd QA-xx-Platform

# 1. 复制环境变量模板并修改 QA_JWT_SECRET_KEY 与初始管理员密码
cp .env.example .env

# 2. 构建并后台启动（含健康检查与数据卷持久化）
cd deploy
docker compose up -d --build
```

启动完成后访问：
- **平台前端**：`http://127.0.0.1:8080`
- **后端 Swagger 接口文档**：`http://127.0.0.1:8000/docs`

### 方式二：本地源码开发启动（零外部数据库依赖）

> 默认使用 SQLite（WAL 模式 + 自动开启外键级联），无需预先安装 MySQL 或 Redis。

1. **启动后端（Python 3.8+ / 推荐 3.11）**：
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
   pip install -r backend/requirements.txt
   # Linux 服务器执行 UI 自动化前需安装无头浏览器：
   # playwright install --with-deps chromium
   uvicorn app.main:app --app-dir backend --reload --port 8000
   ```
2. **启动前端（Node.js 20+）**：
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. 浏览器打开 `http://127.0.0.1:5173`，首个注册账号将自动成为 **`admin（测试经理）`**（或通过 `.env` 的 `QA_INIT_ADMIN_USERNAME/PASSWORD` 预置）。

---

## 运行自动化测试

```bash
# Linux / macOS
PYTHONPATH=. pytest engine/tests backend/tests -v

# Windows PowerShell
$env:PYTHONPATH="."; .\.venv\Scripts\python.exe -m pytest engine/tests backend/tests -v
```

测试覆盖：接口执行引擎、Playwright 无头浏览器与失败截图、全链路 E2E（注册登录 / OpenAPI 导入 / 套件执行 / 定时触发与 Webhook / 压测与 Locust 导出 / CI 门禁 / RBAC 403 / 跨项目隔离 / 生产密钥与 SSRF 防护）。

---

## 技术栈

- **后端**：Python / FastAPI / SQLAlchemy 2.0 (Async) / Pydantic v2 / PyJWT / APScheduler
- **前端**：Vue 3 / TypeScript / Vite / Element Plus (Dark Mode + zh-CN) / Pinia / ECharts
- **执行引擎**：Pytest + httpx（接口）、Playwright（UI）、AsyncIO + Locust 导出（性能）
- **数据存储**：默认 SQLite（本地/单机零配置），可通过 `QA_DATABASE_URL` 环境变量切换 MySQL 8.0
- **工程与部署**：Docker / Docker Compose / Nginx / GitHub Actions (Ubuntu Linux CI)

---

## 目录结构

```text
QA-xx-Platform/
├── .github/workflows/ci.yml  # Ubuntu Linux CI（全量测试 + 前端构建）
├── backend/                  # FastAPI 后端服务与端到端/安全测试
├── engine/                   # 独立执行引擎（api_runner / ui_runner / perf_runner）
├── frontend/                 # Vue 3 + TypeScript + Element Plus 前端应用
├── deploy/                   # Dockerfiles、Nginx 与 Docker Compose 编排
├── docs/                     # 产品定制文档 (PRD)、架构设计与路线图
├── .env.example              # 生产环境变量配置模板
└── README.md
```

## 文档导航

- [产品定制文档 (PRD v1.0)](./docs/01-product-design.md)
- [分阶段研发路线图 (Phase 0 ~ Phase 5 全部完成)](./docs/02-roadmap.md)
- [系统架构、数据库 ER 模型与三层变量隔离设计](./docs/03-architecture-and-db.md)
- [架构设计复盘与测试开发面试指南](./docs/04-interview-guide.md)
- [Docker 与 CI/CD 部署说明](./deploy/README.md)
