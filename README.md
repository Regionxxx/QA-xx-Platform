# QA-xx-Platform

> 一站式**全链路质量效能平台**（接口自动化 + UI 自动化 + 性能测试 + CI/CD 集成），基于 **FastAPI + Vue 3 + Pytest** 构建，面向软件测试向测试开发转型与中小团队质量工程实战。

## 核心能力规划

| 模块 | 核心功能 | 规划阶段 |
| :--- | :--- | :--- |
| **项目管理与基础底座** | 项目/环境配置、全局变量、用户权限（RBAC）、操作审计 | Phase 1 (MVP) |
| **接口自动化测试** | 接口管理、在线调试、多步骤场景编排、变量提取与断言、Pytest 执行引擎 | Phase 1 (MVP) |
| **测试报告与定时调度** | 实时执行日志、可视化测试报告、Cron 定时任务、企微/钉钉/飞书告警 | Phase 2 |
| **UI 自动化测试** | 基于 Playwright 的 Web 自动化用例编排、元素库管理、失败自动截图/录屏 | Phase 3 |
| **性能测试集成** | 基于 Locust 的压测脚本托管、并发梯度配置、TPS/RT/错误率监控 | Phase 4 |
| **CI/CD 与质量门禁** | Webhook / GitHub Actions / Jenkins 触发、质量红线拦截、效能度量看板 | Phase 5 |

## 技术栈选型

- **后端服务 (`backend/`)**：Python 3.11+ / FastAPI / SQLAlchemy 2.0 (Async) / Pydantic v2 / Alembic
- **前端应用 (`frontend/`)**：Vue 3 / TypeScript / Vite / Element Plus / Pinia / ECharts
- **测试执行引擎 (`engine/`)**：Pytest + httpx/requests（接口）、Playwright（UI）、Locust（性能）
- **数据存储**：SQLite（本地零配置开发）/ MySQL 8.0（生产部署）、Redis（任务队列与实时日志）
- **部署与集成 (`deploy/`)**：Docker / Docker Compose / GitHub Actions

## 目录结构

```text
QA-xx-Platform/
├── docs/                     # 产品定制、架构设计与迭代规划文档
│   ├── 01-product-design.md  # 产品需求与功能定制文档 (PRD)
│   └── 02-roadmap.md         # 分阶段研发路线图
├── backend/                  # FastAPI 后端服务
├── frontend/                 # Vue 3 前端工程
├── engine/                   # 独立测试执行引擎 (Pytest / Playwright / Locust)
├── deploy/                   # Docker Compose 与 CI/CD 部署配置
├── .gitignore
├── LICENSE
└── README.md
```

## 文档导航

- [产品定制文档 (PRD v1.0)](./docs/01-product-design.md)
- [分阶段研发路线图](./docs/02-roadmap.md)
- [系统架构与数据库设计 (v1.0)](./docs/03-architecture-and-db.md)

## 当前进度

- [x] **Phase 0**：仓库初始化、工程目录规范、产品定制 (PRD v1.0) 与系统架构/数据库/API 契约设计
- [x] **Phase 1**：MVP 基础底座 + Pytest 接口执行引擎 + FastAPI 后端 + Vue 3 前端界面 + OpenAPI 导入与三层变量隔离
- [x] **Phase 2**：APScheduler Cron 定时巡检 + 失败重跑 + 钉钉/企微/飞书 Webhook 告警 + 工作台 ECharts 质量趋势看板
- [x] **Phase 3**：Playwright UI 自动化模块（关键字步骤编排、自动复用系统浏览器、失败自动截图留痕与内置 HTML 靶场）
- [x] **Phase 4**：性能压测中心（异步高并发压测引擎、RPS/P95/P99 ECharts 曲线与标准 Locust 脚本导出）
- [x] **Phase 5**：CI/CD 质量门禁 (`POST /api/v1/ci/gate`)、GitHub Actions Ubuntu Linux CI 与 Docker Compose 一键部署

## 本地一键启动（Phase 1 MVP）

1. **启动后端服务（端口 8000）**：
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
   ```
2. **启动前端应用（端口 5173）**：
   ```powershell
   cd frontend
   npm.cmd run dev
   ```
3. 浏览器访问 `http://127.0.0.1:5173` 注册并登录，即可使用内置演示靶场（`http://127.0.0.1:8000/api/v1/demo/*`）体验完整接口自动化闭环。
