# 01 · GPT 交接任务书（可直接作为任务指令）

> 你可以把本文件全文作为任务说明交给 GPT（或配合 `HANDOFF-V3.1-ALL-IN-ONE.md` 一起上传）。

## 你的角色与目标

你接手 **QA-xx-Platform V3.1 迭代**的剩余工作。仓库位于 `D:/xjx/test/study/agent/qa-platform-local`（Windows）。用户此前要求“先写预案文档再执行”，目前预案已写好、部分实现草稿已生成但未完成验证；**用户现在决定把剩下的工作交给你完成**。你的目标是：在既有 V3.0 工作台和当前 V3.1 草稿基础上，**完成 V3.1 的实现、修复、自动化测试、前端构建、浏览器验证、文档收尾和可交付打包**，而不是重新写一遍或只做评审。

## 用户原始需求（6 点）

1. **记录与复盘**：把用户的想法、需求、问题、决策、实现、复盘整理进 V3 文档（`docs/v3/`），随仓库打包 GitHub，便于复盘与自我提升。
2. **请求体表单编辑**：把请求体 JSON 文本框优化为类似 Headers 的键值表单增删，**保留原版 JSON 模式**并加切换按钮；接口维护与节点检查器都可用。
3. **AI-MCP 安全编排**：预留 AI-MCP，让用户对 AI 说需求后能协助自动化编排；核心担忧是 **AI 误删/误改其他人的接口或编排**。采用 **Proposal-Only 提案制**：AI 只读 + 只提交新用例草案；无删除/无直接写既有资产/无审批工具；管理员或项目 owner 人工批准后才追加 1 条新用例；服务端校验 + 审计。
4. **边界与预留**：定时巡检未完成；性能压测希望预留 JMeter 等专业工具接口/提醒；测试套件是否与自动化编排冲突、能否优化。约定：巡检/JMeter **只做注册表+契约+页面提醒（reserved/P1）**，不假装实现；测试套件**不删除**，定位“回归集”（未来用 V3 用例生成回归集替代旧入口）。
5. **用例库规模化**：保留现有风格，解决用例多、模块多：模块搜索树筛选 + 分页 + 舒适/紧凑密度 + 筛选联动；服务端分页/索引入 backlog。
6. **执行日志/失败闭环/公共组件**：运行日志之外加“执行日志”（真实过程日志+用户/traceId/环境）；报错能分析是数据错误、配置错误、环境异常还是功能缺陷；功能错误可保留日志与证据（含截图/快照）发送到缺陷管理并转开发确认修复；沉淀公共组件：开始/关闭提取日志开关、数据库只读“提取/查询/使用”组件及更多公共能力；API 失败用自动生成 SVG 现场快照，真实截图/录屏预留适配器。

## 当前状态（务必先读 `03-当前状态与诊断结果.md`）

- **V3.0 已实现并正在运行**：前端 `http://127.0.0.1:5173`、后端 `http://127.0.0.1:8000`；演示账号 `qa_lead / password123`；当前仍是旧 V3.0（9 条用例 / 8 接口 / 10 模块，初始应测 9、完成 3、未完成 6）。**V3.1 草稿尚未构建/部署**。
- 工作区（分支 `feature/v3.0-implementation`，基于提交 `f5e51a0`）包含 **V3.0 未提交改动 + V3.1 草稿**；未 commit、未 push。
- V3.1 草稿由主 Agent 完成共享脚手架、子任务写完大部分文件后因配额中断；**部分文件未收尾/未验证**。详见 `03`/`04`/`07`。
- 运行服务的临时 DB/构建在 `C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/`；这些临时目录可能随会话结束丢失，需能一键重建（见 `05`）。
- 文档：`docs/v3/` 已整理；`v3.1/README`、`00`、`01`（详细预案）、`02`（草稿状态）、`04`（复盘草稿）已写；`03-implementation-notes.md` 是占位待回填；根 `README` 已加 V3.1 评审指针，`CHANGELOG` 尚未加 V3.1 条目。

## 已确认的默认决策（除非用户另行说明，按此执行）

- AI-MCP：Proposal-Only；审批仅 **admin 或项目 owner**；不自动审批；不提供删除/修改既有资产工具；演示提案是离线克隆（非大模型）；字段级 Patch/自动回滚/LLM planner 入 backlog。
- 功能缺陷：不自动建单，人工确认后转 V2 缺陷中心；数据错误默认引导修正数据，也可人工选择转缺陷；分类仅作建议、可改、保留原始证据。
- 定时巡检/JMeter/Webhook/Jenkins/真实截图：本轮只做预留（注册表 + 契约 + 页面提醒），不接真实执行；但不得删除旧 V2 巡检/性能/套件能力。
- 测试套件：保留并按“回归集”定位；导航/标题改为“测试套件（回归集）”；页面说明关系；不改旧套件功能。
- 用例库：客户端分页（12/24/48/96）+ 模块搜索树 + 密度切换，保留原视觉与操作；服务端分页后续。
- 数据库组件：只读 SELECT/WITH；工作台 DB 弹窗与公共组件页共享 API/规则；本轮允许保留两份 UI（记为技术债），不破坏原功能。

## 必须交付（Definition of Done）

1. **代码完整可用**：修复当前已知问题（见 07），完成未收尾功能；`vue-tsc --noEmit` 0 错误；前端生产构建成功；后端导入/启动正常。
2. **后端测试**：`backend/tests/test_v3_workbench.py` 通过（已更新为 10 条用例/初始 3 完成 7 未完成 + adapters）；补齐并运行 `test_v3_triage.py`、`test_v3_ai_mcp.py`；V2 回归（`test_v2_workspace.py` 等）通过；安全负向测试必须覆盖（见 `06`）。
3. **端到端验证**：按 `05`/`06` 启动并验证：case-001 通过；case-010 故意失败 → 执行日志/失败分类(functional_bug)/证据 → 转缺陷并出现在 `/defects`；capture_logs 关闭无日志；AI 演示提案 → 审批 → 仅新增 1 条用例（既有不变）；请求体 JSON↔表单类型保持；用例库分页/树选/密度；公共组件 DB 查询/提取/使用、日志开关；Schedules/Perf/Suites 说明条；暗色无大问题。
4. **MCP server 验证**：`backend/scripts/v3_mcp_server.py` 能完成 initialize / tools/list / tools/call（只读与创建提案）；确认无 apply/approve/delete 工具。
5. **文档更新**：回填 `docs/v3/v3.1/03-implementation-notes.md`（实际实现/测试/验证证据/边界），把 `04-retrospective.md` 从草稿更新为真实复盘；更新 `docs/v3/v3.1/README.md`、`docs/v3/README.md`、根 `README.md`、`CHANGELOG.md`；更新 `handoff-v3.1/` 中的状态或注明已交付；保持 V3.0 归档准确（当前归档写 9 用例；V3.1 种子为 10 用例，需区分版本说明）。
6. **演示环境**：准备干净的 V3.1 演示数据（reset-demo 后 10 用例/8 接口/10 模块；初始应测 10、完成 3、未完成 7）；重启前后端并验证登录；保留演示账号。
7. **GitHub 打包**：给出提交清单；在正常权限环境 `git add/commit`（不包含临时 DB、node_modules、dist、Token）；分支 `feature/v3.0-implementation`；不要清空 V3.0 未提交改动；如用户要求可推送。

## 安全与数据红线（不可削弱）

- **AI-MCP**：不得增加删除/直接写既有资产/自动审批工具或接口；审批权限在服务端强制（admin/owner）；提案只能追加新用例、不改接口/既有用例；应用前重新校验引用的接口仍存在；重复审批 409；审计/before_snapshot 保留；提案强制静态数据、禁动态 SQL/超限/环；不要为了演示放宽这些。
- **日志/证据**：执行日志、缺陷证据、SVG 快照不得出现明文 Authorization/Cookie/Token/密码；保留脱敏测试。
- **数据库**：只读 SELECT/WITH 守卫不可绕过；不添加写操作；不把真实用户数据带入演示；演示仅用本地合成数据。
- **缺陷/旧功能**：V3 转缺陷写入 V2 缺陷中心时不得覆盖旧缺陷/triage；写前 sync、写后 persist；旧 V2 能力/路由保持可用；旧测试套件不删除。
- **不要**运行全量 `git checkout .` / `git reset --hard` / 删除未跟踪的 V3.0 文件：会丢失整个 V3 工作。

## 已知首步问题（详见 07，先修这些）

1. **case-010 种子图无效**：`backend/app/services/v3_seed.py` 中 case-010 aliases 缺 `pushCoupon`，导致 payOrder/queryOrder 引用非祖先；修复：aliases 改为 `["createUser","verifyRealName","createSubs","pushCoupon","payOrder","queryOrder"]`（并更新相关文档 5→6 节点），然后 reset-demo；或补显式边。已实测加上后：case-010 运行失败、failure_analysis overall=functional_bug、failures[0].alias=queryOrder、execution_logs≈59、traceId/actor 正常。
2. **前端 8 个 vue-tsc 错误**（上次检查）：`V3DbWorkbench.vue` 缺 `rowJsonData`；`V3ToolboxView.vue` 缺 `onLogCaptureChange`；`V3FailureReportDialog.vue` 的 `bug` 可能为 null、`created` emit 类型。修完再构建。
3. 缺失测试：`test_v3_triage.py`、`test_v3_ai_mcp.py` 未创建；MCP server 未测试；前端/浏览器未验证；V3.1 未构建/未部署。
4. 构建/部署：正常环境 `cd frontend; npm install; npm run dev` 或 `npm run build`；若仍在本次沙箱，需使用现有 node_modules 补丁与沙箱安全 Vite 配置（见 05/tools），否则 esbuild spawn EPERM。

## 工作方式建议

1. 先读：`START-HERE.md` → `docs/v3/v3.1/README.md` → `docs/v3/v3.1/01-iteration-plan-analysis.md` → 本目录 `03/04/05/06/07`。
2. 把当前草稿当作 WIP：先跑 `vue-tsc`、pytest（`test_v3_workbench.py` 已 4 passed）、隔离端口 smoke（见 05）；逐项修。不要重写已验证的 V3.0 模块。
3. 若某处与预案/本交接有冲突，以“用户原始需求 + 安全红线”为准，并在 `03`/`04` 记录取舍。
4. 需要用户确认的问题在 `06` 第 3 节；不阻塞的按默认值继续；阻塞项集中问用户。
5. 完成后按 `05` 回填文档、重启、验收；报告实际命令/结果与任何剩余边界。

## 交付物清单

- 可运行的 V3.1 前后端（当前会话服务/或清晰启动说明）
- 通过的自动化测试与验证记录（写入 03）
- 更新后的 docs/v3、根 README/CHANGELOG、交接目录
- git 提交（或明确说明未提交原因与命令）
- 剩余 backlog/开放问题清单