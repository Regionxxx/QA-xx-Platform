# QA-xx-Platform · V4.0.0

[下载 V4.0.0](https://github.com/Regionxxx/QA-xx-Platform/releases/tag/v4.0.0) · [安装与回退](docs/v4/README.md) · [日志核验示例](docs/v3/v3.8/README.md)

在同一张画布上编排接口、查找数据和收集日志。将开始节点连到业务接口，平台自动把结束节点接在区间末尾。批量运行后可按订单核对日志、留下证据、追踪缺陷。

[产品开发日志](docs/08-product-development-log.md) · 从首版到 V4.0 的设计取舍、验证与待办

[V3.4 操作与配置](docs/v3/v3.4/README.md) · 手工测试证据、草稿恢复、独立提单、组件模板与 Docker / K8s 日志试查

[V3.3 操作与验证](docs/v3/v3.3/README.md) · 独立组件、日志采集边界、业务模块树和日报导出

![V3.3 画布编排与采集组件](docs/v3/v3.3/workbench33.png)

基于 FastAPI、Vue 3 和 Pytest 的质量效能平台。V3.1 将接口编排、数据驱动、执行日志和缺陷研判串联到同一个工作台。项目同时保留 V2 的测试套件、UI 自动化、性能测试与巡检功能。

[快速开始](docs/v3/v3.1/03-implementation-notes.md#从空库复现) · [V3 文档中心](docs/v3/README.md) · [V3.1 体验指南](docs/v3/v3.1/README.md) · [更新记录](CHANGELOG.md)

[![Linux CI](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml/badge.svg?branch=release%2Fv4.0)](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.8%2B%20%7C%203.11-blue)
![Vue](https://img.shields.io/badge/Vue-3.5%20%2B%20Element%20Plus-42b883)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 体验 V3.1

![V3.1 测试用例库](docs/v3/v3.1/evidence/cases.png)

1. 按[本地启动说明](docs/v3/v3.1/03-implementation-notes.md#从空库复现)创建独立演示库，在测试用例库打开 `case-001`，批量运行两行数据。
2. 运行 `case-010`，在执行日志查看订单实际状态 PAID 与预期 CANCELLED 的差异。确认后可转入缺陷中心。
3. 在「AI 协作（MCP）」生成离线提案，检查基准用例、节点和风险。管理员或项目负责人批准后仅追加一条用例。

[原始需求与方案](docs/v3/v3.1/00-feedback-and-ideas.md) · [测试与边界](docs/v3/v3.1/03-implementation-notes.md) · [迭代复盘](docs/v3/v3.1/04-retrospective.md) · [V2 升级说明](docs/06-v1-to-v2-upgrade.md)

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
