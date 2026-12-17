# QA-xx-Platform

> 一站式**全链路质量效能平台** v2.0：以业务模块为索书号的“图书馆式”质量资产中心，覆盖接口 / UI / 性能自动化、SQL 落库与请求前后变化校验、AI 草稿审批、失败研判—缺陷—复测闭环、定时巡检与 CI/CD 质量门禁。基于 **FastAPI + Vue 3 + Pytest** 构建，支持 **Docker 一键部署** 与本地零外部依赖启动。
>
> v2.0 能力、升级说明与已知边界见 [CHANGELOG.md](./CHANGELOG.md) 与 [v1.0 → v2.0 升级说明](./docs/06-v1-to-v2-upgrade.md)。
>
> **v3.0 自动化测试工作台已实现**：接口库 / 画布编排 / 数据驱动 / 运行证据 / 用例详情 / 测试日报。实现内容、演示路径与已知边界见 [v3.0 实现说明](./docs/07-v3-workbench.md)。
>
> **V3.1 本地交付** · [六项需求](docs/v3/v3.1/README.md) · [启动、测试和已知边界](docs/v3/v3.1/03-implementation-notes.md) · [复盘](docs/v3/v3.1/04-retrospective.md)

[![Linux CI](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Regionxxx/QA-xx-Platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.8%2B%20%7C%203.11-blue)
![Vue](https://img.shields.io/badge/Vue-3.5%20%2B%20Element%20Plus-42b883)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 快速体验 v3.0（本地）

```powershell
# 后端（默认 8000）
$env:QA_DATABASE_URL = "sqlite+aiosqlite:///C:/path/to/qa_platform_v3.db"
$env:PYTHONPATH = "$PWD;$PWD\backend"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# 前端（默认 5173，/api 代理到 8000）
cd frontend; npm install; npm run dev
```

- 演示账号：`qa_lead / password123`（管理员；登录页提供“填入演示账号”）。
- 建议先看：**自动化编排**（默认打开会员订阅全链路 `case-001`，点击“批量运行”即可看到数据驱动、预期失败、SQL 证据与反向点亮）→ **测试用例库 / 详情** → **测试日报**。
- 详细演示步骤、接口清单、验证记录与未实现边界见 [docs/07-v3-workbench.md](./docs/07-v3-workbench.md)。
- 原 V2 能力仍保留在“历史 / 兼容模块”中，V2 路由与接口未移除。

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
