# QA-xx-Platform 分阶段研发路线图

采用「先跑通端到端 MVP，再逐模块横向扩展」的迭代策略，确保每个阶段都有可运行、可演示、可写入简历的完整交付物。

---

## Phase 0：产品定制与工程初始化（已完成）
- [x] 创建 GitHub 仓库与 Monorepo 工程骨架
- [x] 编写并定稿产品定制文档 (`docs/01-product-design.md`)
- [x] 完成系统架构、数据库 ER 模型与 Phase 1 API 契约设计 (`docs/03-architecture-and-db.md`)

## Phase 1：基础底座 + 接口自动化 MVP（已完成）
- [x] **后端**：FastAPI 项目架构、SQLite/MySQL 异步 ORM、JWT 鉴权、项目管理、环境配置、接口用例/套件/报告 CRUD 与内置演示靶场
- [x] **引擎**：基于 Pytest + httpx 的接口执行器，支持 `{{var}}` 模板变量、JSONPath 变量提取、多维断言校验与结构化结果回传
- [x] **前端**：Vue 3 + TypeScript + Element Plus 框架搭建、登录页、工作台、项目管理、环境配置、接口在线调试/用例编排、测试套件与可视化测试报告
- [x] **闭环**：通过全链路端到端测试与前端生产构建验证，形成「配置 -> 调试 -> 套件编排 -> Pytest 执行 -> 报告落库」完整闭环

## Phase 2：测试计划、定时任务与报告告警（已完成）
- [x] 接口自动化深度增强：OpenAPI/Swagger 一键导入、可视化提取器/断言表单、三层变量作用域隔离与用例克隆
- [x] APScheduler 定时巡检任务（5 位 Cron 表达式、启停控制、手动立即触发、失败自动重跑 0~3 次）
- [x] 多平台 Webhook 告警通知（钉钉 / 企业微信 / 飞书 / 自定义 JSON + 一键连通性测试）
- [x] 工作台 ECharts 双图趋势看板（近期回归通过率折线图 + 执行总耗时柱状图）

## Phase 3：UI 自动化测试接入（已完成）
- [x] Playwright 执行引擎封装 (`engine/ui_runner/`)：支持 9 种关键字动作、自动复用系统 Chrome/Edge、无头/有头切换
- [x] 失败自动截图留痕 + 步骤级手动截图 + 静态截图预览接口与内置 HTML 演示靶场 (`/api/v1/demo/ui-page`)
- [x] 前端可视化步骤编排器与 UI 执行报告抽屉 (`UiCasesView.vue`)

## Phase 4：性能测试模块接入（已完成）
- [x] 高并发异步压测引擎 (`engine/perf_runner/`)：支持 1~200 并发虚拟用户、孵化率梯度、RPS/Avg/P95/P99/错误率采集
- [x] 一键导出标准 Locust 分布式压测脚本 (`locustfile.py`)
- [x] 前端性能压测中心与 ECharts 双轴 RPS/RT 曲线看板 (`PerfView.vue`)

## Phase 5：CI/CD 集成与容器化交付（已完成）
- [x] 开放 CI/CD 质量门禁接口 (`POST /api/v1/ci/gate`)，低于阈值自动返回 `HTTP 422` 阻断发布
- [x] 跨平台换行符规范 (`.gitattributes`) 与 GitHub Actions Ubuntu Linux 自动 CI 流水线 (`.github/workflows/ci.yml`)
- [x] Linux 生产级 Dockerfiles + Nginx 反向代理 + Docker Compose 一键部署 (`deploy/`)
