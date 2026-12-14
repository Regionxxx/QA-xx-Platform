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

## Phase 2：测试计划、定时任务与报告告警
- [ ] 测试套件与多步骤业务场景编排（支持前后置脚本与参数化）
- [ ] APScheduler / Celery 定时巡检任务
- [ ] 可视化测试报告（通过率、耗时分布、失败日志定位）与 Webhook 通知（钉钉/企微/飞书）

## Phase 3：UI 自动化测试接入
- [ ] Playwright 执行引擎封装（元素库、关键字动作、自动等待）
- [ ] 失败自动截图、Trace 回放与报告集成

## Phase 4：性能测试模块接入
- [ ] Locust 压测任务封装与接口用例一键转压测
- [ ] 压测核心指标（TPS / RT / P95 / 错误率）采集与图表展示

## Phase 5：CI/CD 集成与容器化交付
- [ ] 开放 OpenAPI 供 GitHub Actions / Jenkins 触发回归与质量门禁校验
- [ ] 质量效能大盘（趋势统计、不稳定用例识别）
- [ ] Docker Compose 一键部署与完整演示环境搭建
