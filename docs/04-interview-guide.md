# QA-xx-Platform 架构设计复盘与测试开发面试指南

> 本文档提炼自 `QA-xx-Platform` 从 0 到 1 的真实研发与安全加固过程，旨在帮助开发者梳理核心架构决策、关键踩坑排障与高频测试开发（SDET）面试追问。

---

## 一、30 秒电梯演讲（STAR 项目概述）

- **背景 (Situation)**：传统测试团队存在“接口用 Postman、UI 跑本地脚本、压测单独起工具”的资产割裂痛点，功能测试同学维护纯代码脚本门槛高，且缺乏统一的定时巡检与 CI/CD 质量门禁。
- **目标 (Task)**：从 0 到 1 独立设计并实现一套支持多人协作、开箱即用的**全链路质量效能平台**，打通「接口自动化 + Playwright UI 自动化 + 异步并发压测 + Cron 定时告警 + CI 门禁」。
- **行动 (Action)**：
  1. 采用 **FastAPI (Async SQLAlchemy 2.0) + Vue 3 (TypeScript) + 独立 `engine/` 执行层** 三层解耦架构；
  2. 封装 Pytest 接口执行引擎（支持 `{{var}}` 关联提取、`{{$uuid}}`/`{{$timestamp}}` 动态函数、单用例 `dataset` 数据驱动与 OpenAPI 自动导入）、Playwright 关键字 UI 引擎（失败自动全页截图）及 AsyncIO 高并发压测引擎（支持导出标准 Locust 脚本）；
  3. 落地 **三层变量作用域隔离**、**4 角色 RBAC 权限管控**、**可开关 SSRF 出站防护**与敏感请求头自动脱敏，并通过 **GitHub Actions (Ubuntu Linux) + Docker Compose** 实现跨平台持续集成与一键交付。
- **结果 (Result)**：完整交付 8 大功能模块与 10 项端到端/安全回归测试套件，支持一键初始化全链路演示工程与 CI 质量红线（HTTP 422）自动阻断发布。

---

## 二、核心技术难点与真实排障复盘（面试必讲一手故事）

### 难点 1：FastAPI 异步事件循环自死锁（实机踩坑与根治）
- **现象**：在联调内置靶场接口时，前端调用 `POST /api/v1/api-cases/debug` 调试本机 `/api/v1/demo/login`，请求总是精确卡死 `15000ms` 后超时失败（`HTTP 0`）。
- **根因定位**：FastAPI 的 `async def` 路由运行在单线程 `asyncio` 事件循环上，而早期执行引擎内部直接调用了同步阻塞的 `httpx.Client`（以及 `subprocess.run` 调起 Pytest）。当被测目标恰好也是当前 Uvicorn 实例时，事件循环被同步 I/O 阻塞，无法接收并处理发给自己的 `/demo/login` 请求，形成典型的**单事件循环自死锁**。
- **解决方案**：使用 `starlette.concurrency.run_in_threadpool` 将同步 HTTP 调试、Pytest 子进程执行、Playwright 同步浏览器驱动与 Webhook 推送统一卸载到工作线程池，释放主事件循环，响应耗时从 15s 超时降至 `20ms` 以内。

### 难点 2：多人协同与多环境切换下的「三层变量作用域隔离」
- **痛点**：单步在线调试依赖前置登录 Token，若直接回写数据库环境变量，会导致多人协同互相覆盖；若仅存全局本地缓存，切换项目或从 `TEST` 切到 `STAGING` 环境时又会发生跨环境 Token 串味。
- **架构解法**：设计严格的三层变量隔离与优先级覆盖模型：
  1. **环境变量（团队共享，落库只读基准）**：单人在线调试绝不回写篡改；
  2. **个人调试会话池（客户端按 `userId:projectId:envId` 分区隔离）**：记录变量来源用例，支持开关控制自动接力与单条清理，切项目/切环境自动隔离；
  3. **套件运行态沙箱（服务端每次执行独立内存字典）**：每次触发套件或定时巡检均创建全新 `context_vars`，执行完毕即销毁，高并发零冲突。

### 难点 3：测试平台的自身安全性加固（RBAC + SSRF + 脱敏）
- **4 角色前后端双重 RBAC**：区分 `admin（测试经理）` / `sdet（测试开发）` / `tester（测试工程师）` / `viewer（研发/产品只读）`；公开注册禁止自选高权限角色，支持环境变量 `QA_INIT_ADMIN_*` 预置初始管理员防止抢注，前后端按钮显隐与 `HTTP 403` 严格对齐。
- **可配置 SSRF 防护 (`url_guard.py`)**：测试平台天然需要向外发请求，公网部署存在探测内网与云元数据（`169.254.169.254`）的 SSRF 风险。通过 `QA_BLOCK_PRIVATE_NETWORK` 开关 + DNS 解析 IP 校验 + `QA_ALLOWED_HOSTS` 白名单，兼顾了公网部署安全与内网测试灵活性。
- **敏感数据保护**：测试报告落库前自动将 `Authorization`、`Cookie`、`X-Api-Key` 等请求头脱敏为 `******`，UI 截图接口强制校验 JWT。

---

## 三、高频面试官追问参考回答

1. **问：为什么执行引擎 (`engine/`) 要和后端业务层 (`backend/`) 拆开，并且支持 Pytest 子进程驱动？**
   - **答**：一是职责解耦，`engine/` 不依赖 FastAPI 或数据库，既能被 Web 接口调用，也能在命令行或未来分布式 Worker 节点独立运行；二是通过 Pytest 子进程隔离单次回归上下文，天然兼容 Pytest 的参数化、断言生态与退出码，后续接入 Allure 或分布式 Celery Worker 无需重写核心引擎。

2. **问：如果一个测试套件有 500 条用例或者压测要跑 10 分钟，你现在的架构怎么演进？**
   - **答**：当前面向中小团队轻量化单机部署，采用线程池卸载 + 前端 150s 超时保证零外部依赖（不用强绑 Redis/MQ）。演进到大规模场景时，只需将 `POST /executions/run` 改为写入 `status=queued` 报告并投递到 **Redis + Celery/ARQ Worker** 立即返回 `202 Accepted` + `report_id`，前端通过轮询或 SSE/WebSocket 订阅实时执行进度与流式日志即可，数据库表结构甚至无需大改。

3. **问：本地在 Windows 开发，怎么保证部署到 Linux 服务器不会水土不服？**
   - **答**：四层保障：① 代码层全量使用 `pathlib.Path`、`sys.executable` 与 `os.pathsep`；② Playwright 封装了 `chrome -> msedge -> bundled chromium` 自动降级策略；③ `.gitattributes` 强制全仓库 `LF` 换行符；④ 每次 `git push` 自动触发 GitHub Actions 的 `ubuntu-latest` 云端流水线跑完 10 项后端/引擎测试与前端构建，并通过 Linux 多阶段 `Dockerfile` + `docker-compose.yml` 固化运行环境。
