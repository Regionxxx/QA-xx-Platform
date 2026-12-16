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

---

## Phase 6：v2.0 图书馆式质量资产平台（本地已完成，待发布审批）

- [x] 业务模块树（责任开发绑定）、A-Z 索书号书架、Ctrl+K 全局检索、统一编号与一键规范编号
- [x] 测试用例库、AI 需求草稿审批、模块化接口调试、CSV 数据集与逐组执行回写
- [x] 被测数据库连接池配置、服务端强制只读 SQL 探针、Post-SQL 字段核对与 Pre/Post Delta 变化对比
- [x] 内置演示业务表 t_cloud_orders / t_tenant_quota / t_iam_audit_log、失败证据包、待研判池、缺陷跟踪与一键复测
- [x] 严格用例文件导入适配（.csv/.json/.md）、模板下载与逐行错误预检；五大模块实战范例与 SQL 校验示例
- [x] 后端 v2 工作区持久化、v2 自动化测试、v2.0 文档（PRD / 架构 / 面试指南 / README / CHANGELOG）
- [ ] GitHub 远端发布（等待反重力与用户审批后执行）

## 后续规划（v2.x）

- 外部数据库真实连接器（MySQL / PostgreSQL / DM8）、只读账号与连接级保护
- 模块级巡检服务端定时调度、真实通知投递、通知重试与外部缺陷平台对接
- AI Key 后端托管、工作区并发冲突合并、审计日志与移动端/窄屏体验适配
