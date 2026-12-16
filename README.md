# QA-xx-Platform

> 一站式**全链路质量效能平台** v2.0：以业务模块为索书号的“图书馆式”质量资产中心，覆盖接口 / UI / 性能自动化、SQL 落库与请求前后变化校验、AI 草稿审批、失败研判—缺陷—复测闭环、定时巡检与 CI/CD 质量门禁。基于 **FastAPI + Vue 3 + Pytest** 构建，支持 **Docker 一键部署** 与本地零外部依赖启动。
>
> v2.0 能力、升级说明与已知边界见 [CHANGELOG.md](./CHANGELOG.md) 与 [v1.0 → v2.0 升级说明](./docs/06-v1-to-v2-upgrade.md)。

[![Linux CI](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.8%2B%20%7C%203.11-blue)
![Vue](https://img.shields.io/badge/Vue-3.5%20%2B%20Element%20Plus-42b883)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 界面实机预览

### v2.0 图书馆式质量资产中心

#### 1. 图书馆式全局检索与 A-Z 索书号导览
![图书馆式全局检索与 A-Z 索书号导览](./docs/images/v2-library-catalog.png)

#### 2. SQL 落库与请求前后变化校验
![SQL 落库与请求前后变化校验](./docs/images/v2-sql-delta-check.png)

#### 3. 失败证据包与缺陷闭环
![失败证据包与缺陷闭环](./docs/images/v2-defect-evidence.png)

### 基础引擎界面

#### 1. 暗黑模式工作台看板（一键导入演示工程 + ECharts 双图自适应）
![暗黑模式工作台看板](./docs/images/dashboard-dark.png)

#### 2. 亮色模式 · 接口可视化断言/提取器与数据驱动编排
![接口可视化断言与数据驱动编排](./docs/images/api-visual-builder.png)

#### 3. Playwright UI 自动化 · 关键字步骤明细与鉴权内联截图
![Playwright UI 自动化执行报告与截图](./docs/images/ui-playwright-report.png)

---

## 核心特性

| 模块 | 已实现能力 |
| :--- | :--- |
| **图书馆式资产编目与检索** | 业务模块树（BILL / ECS / IAM / MKT / OPS 等索书号）+ 责任开发绑定、**Ctrl + K 全局检索台**、A-Z 索书号书架、用例/接口/缺陷多维有序列表、统一编号（TC / DRAFT / API / BUG）与一键规范编号 |
| **测试用例库与 AI 草稿审批** | 模块树 + 用例详情档案（前置/数据/步骤/预期/SQL/实际结果）、AI 需求生成草稿（离线引擎默认，可选 DeepSeek/OpenAI 兼容）、DRAFT 待审批箱、审批后自动换发正式编号、单条/批量自动化执行回填 |
| **模块化接口调试与数据驱动** | 按模块定位异常接口、分组接口、JSONPath/正则/Header 提取、多组数据集与 CSV 导入、逐组执行汇总、结果回写关联用例、失败进待研判池 |
| **SQL 落库与前后变化校验** | 被测数据库连接池配置、服务端强制只读 SQL 探针、Post-SQL 字段核对、Pre/Post Delta 变化对比、行数核对、{{var}} 变量渲染、Before/After 快照与 SQL 执行日志 |
| **失败研判与缺陷闭环** | 冻结请求/响应/断言/SQL 证据包、待研判池（转 Bug / 忽略误报）、缺陷状态机与模块责任开发路由、一键自动化复测（通过关闭 / 失败重开）、通知 Payload 预留 |
| **严格用例导入适配** | 支持 .csv（UTF-8/BOM/GBK）/ .json 对象数组 / .md 表格；模板下载、2MB 上限、格式拦截、逐行错误预览、自动建模块树与关联接口 |
| **工作台质量看板** | 支持「当前项目 / 全部项目」视图一键切换、**一键导入全链路演示工程**、5 项 KPI 概览指标、ECharts 暗黑模式自适应双图 |
| **接口自动化测试** | Pytest + httpx 执行引擎、`{{var}}` 模板变量与 **`{{$uuid}}` / `{{$timestamp}}` / `{{$random_int}}` 动态内置函数**、**单用例多组参数化数据驱动 (`dataset`)**、JSONPath/Header/正则提取、可视化断言表单、**Swagger/OpenAPI 一键导入**、三层作用域隔离的个人调试变量池 |
| **UI 自动化测试** | Playwright 关键字步骤编排（9 种动作）、自动复用系统浏览器或 Linux 无头 Chromium、**失败自动全页截图**与鉴权预览、内置 HTML 演示靶场 |
| **性能压测中心** | 异步高并发压测引擎（1~200 并发）、RPS / Avg / P50 / P95 / P99 / 错误率实时采集、ECharts 双轴曲线、**一键导出标准 Locust 脚本** |
| **定时巡检与告警** | APScheduler 5 位 Cron 调度、启停控制、失败自动重跑（0~3 次）、钉钉 / 企业微信 / 飞书 / 自定义 Webhook 告警与连通性测试 |
| **CI/CD 质量门禁** | 开放 `POST /api/v1/ci/gate` 接口，通过率低于阈值返回 `HTTP 422` 自动阻断发布；配套 GitHub Actions Ubuntu Linux 自动 CI |
| **企业级安全与 RBAC** | 4 角色权限体系（`admin / sdet / tester / viewer`）、越权 `403` 拦截、环境变量预置初始管理员、`QA_ENV=prod` 强密钥校验、可开关 SSRF 出站防护、报告敏感请求头自动脱敏 |
| **现代研发效能 UI** | 亮 / 暗双主题无缝切换、可折叠分组侧边栏、Element Plus 全站中文化、SaaS 分屏登录页 |

---

## v2.0 功能入口

| 页面 | 路由 | 说明 |
| :--- | :--- | :--- |
| 测试用例库 | /test-cases | 模块树 + 用例档案 + AI 草稿待审批箱 + 文件导入适配器 |
| 模块化接口调试 | /api-cases | 分组接口、数据集、SQL 规则、批量执行与模块巡检配置 |
| 失败研判与缺陷 | /defects | 失败证据待研判池 + 缺陷跟踪与一键复测 |
| 环境配置 | /environments | HTTP 环境 + 被测业务数据库连接池 |
| 全局检索 | 任意页面 Ctrl + K | 模块 / 用例 / 接口 / SQL 规则 / 缺陷跨资产检索 |

### v2.0 当前边界

- SQL 落库与前后变化校验对内置演示 SQLite 业务表（t_cloud_orders、t_tenant_quota 等）真实执行；MySQL / PostgreSQL / DM8 连接池属于配置预留，真实外部数据库适配在后续版本补齐。
- 模块级巡检当前提供规则配置与手动联动；服务端真正按 cron 调度、通知重试与外部缺陷平台真实对接仍需接入既有调度/Webhook 基础设施。
- 真实大模型模式由用户在本机浏览器中填写 API Key；默认离线引擎可独立使用，生产建议改为后端代理。
- v2 工作区采用项目级快照持久化，多人并发编辑的冲突合并尚未纳入 v2.0。

---

## v1.0 → v2.0 升级速览

| 方向 | v1.0 | v2.0 |
| :--- | :--- | :--- |
| 资产组织 | 项目 / 功能页 + 列表筛选 | 模块索书号树 + A-Z 书架 + Ctrl + K 全局检索 |
| 测试资产 | 接口 / UI / 性能任务台账 | 新增功能测试用例库、AI 草稿审批、统一 TC / DRAFT / API / BUG 编号 |
| 验证深度 | HTTP 响应断言 | 响应 + SQL 落库字段 + Pre/Post Delta 双证据 |
| 失败闭环 | 报告与日志 | 证据包 → 待研判 → 缺陷 → 一键复测 |
| 数据与安全 | 关系型业务表；RBAC / SSRF / 脱敏 | 新增项目级工作区快照与演示业务表；SQL 服务端强制只读 |
| 兼容与迁移 | — | v1 API、数据表、页面与执行引擎全部保留，增量升级 |

完整对照、页面/API 变化、迁移步骤与验收清单见 [v1.0 → v2.0 升级说明](./docs/06-v1-to-v2-upgrade.md)。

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

测试覆盖：接口执行引擎、Playwright 无头浏览器与失败截图、全链路 E2E（注册登录 / OpenAPI 导入 / 套件执行 / 定时触发与 Webhook / 压测与 Locust 导出 / CI 门禁 / RBAC 403 / 跨项目隔离 / 生产密钥与 SSRF 防护），以及 v2.0 新增的工作区持久化、SQL 探针与前后变化、只读保护、严格文件导入校验。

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
├── docs/                     # PRD、架构、路线图、升级说明、面试指南与文档索引
├── CHANGELOG.md              # v2.0 版本变更日志
├── .env.example              # 生产环境变量配置模板
└── README.md
```

## 文档导航

- [文档总索引](./docs/README.md)
- [v1.0 → v2.0 升级说明](./docs/06-v1-to-v2-upgrade.md)
- [产品定制文档 (PRD v2.0)](./docs/01-product-design.md)
- [分阶段研发路线图 (Phase 0 ~ Phase 6)](./docs/02-roadmap.md)
- [系统架构、数据库 ER 模型与三层变量隔离设计 (v2.0)](./docs/03-architecture-and-db.md)
- [研发复盘与测试开发面试指南 (AI 协同 + v2.0)](./docs/04-interview-guide.md)
- [版本变更日志 (CHANGELOG.md)](./CHANGELOG.md)
- [Docker 与 CI/CD 部署说明](./deploy/README.md)
