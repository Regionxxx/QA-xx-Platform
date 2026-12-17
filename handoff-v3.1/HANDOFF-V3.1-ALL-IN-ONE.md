> **2026-12-17 已归档**　以下为接手前的历史记录。当前版本见 [V3.1 实现与验收](../docs/v3/v3.1/03-implementation-notes.md)。case-010 现为含发券的六节点流程。

# QA-xx-Platform · V3.1 交接总集（ALL-IN-ONE）

> 生成时间：2026-12-17（Asia/Shanghai）。本文件是 `handoff-v3.1/` 的单文件总集，适合直接上传/粘贴给 GPT。
> **重要**：V3.0 正在运行（5173/8000），V3.1 尚未完成/未编译/未部署；工作区有未编译草稿（详见第 4 部分与 `03`/`07`）。若 GPT 需要编码，请同时提供仓库 `qa-platform-local/`（本文件不内嵌源码）。

## 目录

1. [给 GPT 的任务书](#1-给-gpt-的任务书)
2. [用户需求与原话](#2-用户需求与原话)
3. [当前状态与诊断结果](#3-当前状态与诊断结果)
4. [代码地图与草稿清单](#4-代码地图与草稿清单)
5. [环境-启动-构建-测试指南](#5-环境-启动-构建-测试指南)
6. [验收清单与安全红线](#6-验收清单与安全红线)
7. [已知问题-未完成项-下一步](#7-已知问题-未完成项-下一步)
8. [附录：V3.1 评审总览与详细预案](#8-附录v31-评审总览与详细预案)

---

#### 01 · GPT 交接任务书（可直接作为任务指令）

> 你可以把本文件全文作为任务说明交给 GPT（或配合 `HANDOFF-V3.1-ALL-IN-ONE.md` 一起上传）。

#### 你的角色与目标

你接手 **QA-xx-Platform V3.1 迭代**的剩余工作。仓库位于 `D:/xjx/test/study/agent/qa-platform-local`（Windows）。用户此前要求“先写预案文档再执行”，目前预案已写好、部分实现草稿已生成但未完成验证；**用户现在决定把剩下的工作交给你完成**。你的目标是：在既有 V3.0 工作台和当前 V3.1 草稿基础上，**完成 V3.1 的实现、修复、自动化测试、前端构建、浏览器验证、文档收尾和可交付打包**，而不是重新写一遍或只做评审。

#### 用户原始需求（6 点）

1. **记录与复盘**：把用户的想法、需求、问题、决策、实现、复盘整理进 V3 文档（`docs/v3/`），随仓库打包 GitHub，便于复盘与自我提升。
2. **请求体表单编辑**：把请求体 JSON 文本框优化为类似 Headers 的键值表单增删，**保留原版 JSON 模式**并加切换按钮；接口维护与节点检查器都可用。
3. **AI-MCP 安全编排**：预留 AI-MCP，让用户对 AI 说需求后能协助自动化编排；核心担忧是 **AI 误删/误改其他人的接口或编排**。采用 **Proposal-Only 提案制**：AI 只读 + 只提交新用例草案；无删除/无直接写既有资产/无审批工具；管理员或项目 owner 人工批准后才追加 1 条新用例；服务端校验 + 审计。
4. **边界与预留**：定时巡检未完成；性能压测希望预留 JMeter 等专业工具接口/提醒；测试套件是否与自动化编排冲突、能否优化。约定：巡检/JMeter **只做注册表+契约+页面提醒（reserved/P1）**，不假装实现；测试套件**不删除**，定位“回归集”（未来用 V3 用例生成回归集替代旧入口）。
5. **用例库规模化**：保留现有风格，解决用例多、模块多：模块搜索树筛选 + 分页 + 舒适/紧凑密度 + 筛选联动；服务端分页/索引入 backlog。
6. **执行日志/失败闭环/公共组件**：运行日志之外加“执行日志”（真实过程日志+用户/traceId/环境）；报错能分析是数据错误、配置错误、环境异常还是功能缺陷；功能错误可保留日志与证据（含截图/快照）发送到缺陷管理并转开发确认修复；沉淀公共组件：开始/关闭提取日志开关、数据库只读“提取/查询/使用”组件及更多公共能力；API 失败用自动生成 SVG 现场快照，真实截图/录屏预留适配器。

#### 当前状态（务必先读 `03-当前状态与诊断结果.md`）

- **V3.0 已实现并正在运行**：前端 `http://127.0.0.1:5173`、后端 `http://127.0.0.1:8000`；演示账号 `qa_lead / password123`；当前仍是旧 V3.0（9 条用例 / 8 接口 / 10 模块，初始应测 9、完成 3、未完成 6）。**V3.1 草稿尚未构建/部署**。
- 工作区（分支 `feature/v3.0-implementation`，基于提交 `f5e51a0`）包含 **V3.0 未提交改动 + V3.1 草稿**；未 commit、未 push。
- V3.1 草稿由主 Agent 完成共享脚手架、子任务写完大部分文件后因配额中断；**部分文件未收尾/未验证**。详见 `03`/`04`/`07`。
- 运行服务的临时 DB/构建在 `C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/`；这些临时目录可能随会话结束丢失，需能一键重建（见 `05`）。
- 文档：`docs/v3/` 已整理；`v3.1/README`、`00`、`01`（详细预案）、`02`（草稿状态）、`04`（复盘草稿）已写；`03-implementation-notes.md` 是占位待回填；根 `README` 已加 V3.1 评审指针，`CHANGELOG` 尚未加 V3.1 条目。

#### 已确认的默认决策（除非用户另行说明，按此执行）

- AI-MCP：Proposal-Only；审批仅 **admin 或项目 owner**；不自动审批；不提供删除/修改既有资产工具；演示提案是离线克隆（非大模型）；字段级 Patch/自动回滚/LLM planner 入 backlog。
- 功能缺陷：不自动建单，人工确认后转 V2 缺陷中心；数据错误默认引导修正数据，也可人工选择转缺陷；分类仅作建议、可改、保留原始证据。
- 定时巡检/JMeter/Webhook/Jenkins/真实截图：本轮只做预留（注册表 + 契约 + 页面提醒），不接真实执行；但不得删除旧 V2 巡检/性能/套件能力。
- 测试套件：保留并按“回归集”定位；导航/标题改为“测试套件（回归集）”；页面说明关系；不改旧套件功能。
- 用例库：客户端分页（12/24/48/96）+ 模块搜索树 + 密度切换，保留原视觉与操作；服务端分页后续。
- 数据库组件：只读 SELECT/WITH；工作台 DB 弹窗与公共组件页共享 API/规则；本轮允许保留两份 UI（记为技术债），不破坏原功能。

#### 必须交付（Definition of Done）

1. **代码完整可用**：修复当前已知问题（见 07），完成未收尾功能；`vue-tsc --noEmit` 0 错误；前端生产构建成功；后端导入/启动正常。
2. **后端测试**：`backend/tests/test_v3_workbench.py` 通过（已更新为 10 条用例/初始 3 完成 7 未完成 + adapters）；补齐并运行 `test_v3_triage.py`、`test_v3_ai_mcp.py`；V2 回归（`test_v2_workspace.py` 等）通过；安全负向测试必须覆盖（见 `06`）。
3. **端到端验证**：按 `05`/`06` 启动并验证：case-001 通过；case-010 故意失败 → 执行日志/失败分类(functional_bug)/证据 → 转缺陷并出现在 `/defects`；capture_logs 关闭无日志；AI 演示提案 → 审批 → 仅新增 1 条用例（既有不变）；请求体 JSON↔表单类型保持；用例库分页/树选/密度；公共组件 DB 查询/提取/使用、日志开关；Schedules/Perf/Suites 说明条；暗色无大问题。
4. **MCP server 验证**：`backend/scripts/v3_mcp_server.py` 能完成 initialize / tools/list / tools/call（只读与创建提案）；确认无 apply/approve/delete 工具。
5. **文档更新**：回填 `docs/v3/v3.1/03-implementation-notes.md`（实际实现/测试/验证证据/边界），把 `04-retrospective.md` 从草稿更新为真实复盘；更新 `docs/v3/v3.1/README.md`、`docs/v3/README.md`、根 `README.md`、`CHANGELOG.md`；更新 `handoff-v3.1/` 中的状态或注明已交付；保持 V3.0 归档准确（当前归档写 9 用例；V3.1 种子为 10 用例，需区分版本说明）。
6. **演示环境**：准备干净的 V3.1 演示数据（reset-demo 后 10 用例/8 接口/10 模块；初始应测 10、完成 3、未完成 7）；重启前后端并验证登录；保留演示账号。
7. **GitHub 打包**：给出提交清单；在正常权限环境 `git add/commit`（不包含临时 DB、node_modules、dist、Token）；分支 `feature/v3.0-implementation`；不要清空 V3.0 未提交改动；如用户要求可推送。

#### 安全与数据红线（不可削弱）

- **AI-MCP**：不得增加删除/直接写既有资产/自动审批工具或接口；审批权限在服务端强制（admin/owner）；提案只能追加新用例、不改接口/既有用例；应用前重新校验引用的接口仍存在；重复审批 409；审计/before_snapshot 保留；提案强制静态数据、禁动态 SQL/超限/环；不要为了演示放宽这些。
- **日志/证据**：执行日志、缺陷证据、SVG 快照不得出现明文 Authorization/Cookie/Token/密码；保留脱敏测试。
- **数据库**：只读 SELECT/WITH 守卫不可绕过；不添加写操作；不把真实用户数据带入演示；演示仅用本地合成数据。
- **缺陷/旧功能**：V3 转缺陷写入 V2 缺陷中心时不得覆盖旧缺陷/triage；写前 sync、写后 persist；旧 V2 能力/路由保持可用；旧测试套件不删除。
- **不要**运行全量 `git checkout .` / `git reset --hard` / 删除未跟踪的 V3.0 文件：会丢失整个 V3 工作。

#### 已知首步问题（详见 07，先修这些）

1. **case-010 种子图无效**：`backend/app/services/v3_seed.py` 中 case-010 aliases 缺 `pushCoupon`，导致 payOrder/queryOrder 引用非祖先；修复：aliases 改为 `["createUser","verifyRealName","createSubs","pushCoupon","payOrder","queryOrder"]`（并更新相关文档 5→6 节点），然后 reset-demo；或补显式边。已实测加上后：case-010 运行失败、failure_analysis overall=functional_bug、failures[0].alias=queryOrder、execution_logs≈59、traceId/actor 正常。
2. **前端 8 个 vue-tsc 错误**（上次检查）：`V3DbWorkbench.vue` 缺 `rowJsonData`；`V3ToolboxView.vue` 缺 `onLogCaptureChange`；`V3FailureReportDialog.vue` 的 `bug` 可能为 null、`created` emit 类型。修完再构建。
3. 缺失测试：`test_v3_triage.py`、`test_v3_ai_mcp.py` 未创建；MCP server 未测试；前端/浏览器未验证；V3.1 未构建/未部署。
4. 构建/部署：正常环境 `cd frontend; npm install; npm run dev` 或 `npm run build`；若仍在本次沙箱，需使用现有 node_modules 补丁与沙箱安全 Vite 配置（见 05/tools），否则 esbuild spawn EPERM。

#### 工作方式建议

1. 先读：`START-HERE.md` → `docs/v3/v3.1/README.md` → `docs/v3/v3.1/01-iteration-plan-analysis.md` → 本目录 `03/04/05/06/07`。
2. 把当前草稿当作 WIP：先跑 `vue-tsc`、pytest（`test_v3_workbench.py` 已 4 passed）、隔离端口 smoke（见 05）；逐项修。不要重写已验证的 V3.0 模块。
3. 若某处与预案/本交接有冲突，以“用户原始需求 + 安全红线”为准，并在 `03`/`04` 记录取舍。
4. 需要用户确认的问题在 `06` 第 3 节；不阻塞的按默认值继续；阻塞项集中问用户。
5. 完成后按 `05` 回填文档、重启、验收；报告实际命令/结果与任何剩余边界。

#### 交付物清单

- 可运行的 V3.1 前后端（当前会话服务/或清晰启动说明）
- 通过的自动化测试与验证记录（写入 03）
- 更新后的 docs/v3、根 README/CHANGELOG、交接目录
- git 提交（或明确说明未提交原因与命令）
- 剩余 backlog/开放问题清单

---

#### 02 · 用户需求、原话与方案摘要

> 更完整原话/截图信息见 `docs/v3/v3.1/00-feedback-and-ideas.md`；完整方案/契约见 `docs/v3/v3.1/01-iteration-plan-analysis.md`。

#### 1. 用户第二轮原话（6 点）

> **1、** “就是把我提到的想法，需求，问题等等都记录起来整理成文档一起放在v3中到时候要一起打包git到GitHub上的，因为我还是需要复盘，我自身也需要提升；”
>
> **2、** “就是我给出的图片1这一块能否再优化成表单进行增删像图2一样，原版保留的基础上加一切换的按钮完善这个模块；”
>
> **3、** “就是我想能够预留一个ai-mcp接口能够说是我跟ai说了需求，能否直接让ai帮我操作去自动化编排，或者到时候你看这个地方有什么更值得提升的想法就单我提出的这个想法，但是我又怕ai操作过程中误删其他人的接口或者自动化编排（这个地方的用词可能不对，你应该懂我意思）；”
>
> **4、** “这个定时巡检还没有完成，以及性能压测中心最好还是能调用专业的工具来执行jmeter等（当然我们暂时并不需要但可以预留一个接口或者什么功能提醒开发者这里可以添加jmeter你说对吧），然后就是这个测试套件是不是可以优化掉了（按你的理解这个会不会和自动化编排冲突了呢？）；”
>
> **5、** “这个测试用例库这整体风格我还是很喜欢的，就是用例多起来了怎么办、模块多起来了怎么办？（你看看怎么优化、风格保留）；”
>
> **6、** “运行日志这一块还可以加一个执行日志，就是获取真实执行过程中的日志信息，以及用户信息等，就是一单接口报错那么就可以添加这个去提取日志进行分析是数据错误还是什么类型的错误，如果是功能出错了那么就可以把日志保留发送到缺陷管理并且附带各种截图证据转到开发那确认并修复，但是这个模块，我是有一个想法的就是公共功能组件，开始提取日志组件和关闭提取日志组件这样的公共组件，当然数据库提取组件也可以弄一个，你看和我们之前提到的需求有没有冲突，这个数据库组件可以有是提取，可以有是查询，也可以有使用等等你多扩展一下思维帮我补充，这个公共功能组件我觉得应该还可以。”

#### 2. 附带截图信息（用户提供）

1. 测试用例库列表：统计条（用例总数/已完成/需关注/待执行）、筛选栏（搜索/模块/状态/优先级）、卡片式用例列表、状态 pill、去编排/查看详情/编辑/删除；用户明确“整体风格很喜欢”。
2. 请求体 JSON 编辑框：`{ "phone": "{{data.phone}}", "idNo": "{{data.idNo}}", "name": "{{data.name}}" }`，其中变量引用被标红波浪线；对比图是 Headers 键值行（Authorization / Bearer {{nodes.createUser.token}}）。
3. 定时巡检页面：空表“暂无数据”。
4. 运行日志截图：运行通过、2/2 行、反向点亮 8 个接口、节点卡片与证据入口。
5. 测试用例库列表（同一风格）截图。

#### 3. 逐点方案摘要（详见 01 预案）

| 点 | 方案 | 本轮范围 |
| :--- | :--- | :--- |
| ① 文档/复盘 | `docs/v3/v3.1/`：00 原话+问题、01 预案、02 草稿状态、03 实现记录、04 复盘；归档 PRD 与 V3.0；README 打包清单 | 文档已写（评审中）；03/04 待完成回填 |
| ② 请求体表单 | `V3BodyEditor.vue`：JSON 源码默认 + 表单键值切换；增删行；保留 number/boolean/null/object/array；新增字段默认字符串；非法 JSON/顶层数组阻止切表单；raw/none 不变；接入接口弹窗与节点检查器 | 草稿已有，待修/验证 |
| ③ AI-MCP | Proposal-Only：AI 只读 + 只提交新用例草案；无删除/无修改既有/无审批工具；admin/owner 批准后仅追加 1 条新用例；服务端校验+审计+before_snapshot；MCP stdio server + `/ai-mcp` 页 + 离线演示提案 | 后端草稿经隔离 probe 基本可用；UI 未验证；MCP 未测；安全测试待补 |
| ④ 巡检/JMeter/套件 | 巡检/JMeter 只做注册表+契约+页面提醒（reserved/P1），不执行真实能力；套件不删除，定位“回归集”，与单用例编排互补；未来 V3 用例生成回归集替代旧入口 | 草稿已有，待验证/文档 |
| ⑤ 用例库规模化 | 模块搜索树筛选 + 分页(12/24/48/96) + 舒适/紧凑密度 + 筛选联动；保留视觉与操作；服务端分页入 backlog | 草稿已有，待验证 |
| ⑥ 日志/失败/缺陷/公共组件 | 引擎级执行日志（traceId/用户/环境/阶段，脱敏）+ 日志提取开关；失败分类 5 类（functional_bug/data_error/configuration_error/environment_error/unknown），仅建议可人工改、不自动建单；SVG 现场快照；转 V2 缺陷中心；公共组件页：日志开关、数据库只读查询/提取/使用、证据入口、适配器注册表；case-010 故意失败演示 | 后端草稿基本可用；前端草稿接近可编译；待修/验证 |

#### 4. 待用户确认的问题（不阻塞默认执行；按默认值亦可）

1. AI 提案审批：默认 **admin 或项目 owner**；是否加测试经理/双人复核？
2. 功能缺陷是否自动建单：默认 **人工确认、不自动建单**；是否要默认关闭开关？
3. 测试套件路线：默认保留为回归集；是否希望更早隐藏/迁移？
4. JMeter 形态：本地进程 / 容器 runner？默认本轮只预留契约。
5. 失败分类：默认“建议分类+人可改+原始证据”；是否需要人工纠偏样本/LLM 辅助？
6. 执行日志保留期/独立表/检索：默认随 run 返回/保存在 summary。
7. 用例库是否还需保存视图/批量操作/按模块分组：默认本轮不做。
8. 范围/节奏：默认按 6 点一轮落地（JMeter/调度只预留）；若用户希望先做主线，可优先“日志→缺陷”或“AI-MCP”。

#### 5. 过程记录（需在复盘中保留）

- 用户要求“先写预案文档分析，再执行编译”；我完成 00/01/PRD 归档后过早启动了并行实现，用户纠正后立即停止；根 README/CHANGELOG 的“已落地”表述已回退；运行中的 V3.0 服务未受影响。
- 并行子任务全部因 QUOTA 中断，留下未编译草稿；当前已整理为 `02-draft-artifacts-and-cleanup.md`，由 GPT 接手完成剩余工作。
- 复盘与用户自我提升问题见 `docs/v3/v3.1/04-retrospective.md`；完成实现后需回填真实 Keep/Problem/Improve。

---

#### 03 · 当前状态与诊断结果（截至 2026-12-17 15:20 左右）

> 本文只记录已经核实的事实；未验证项明确标注。所有诊断均为只读/隔离环境执行，未修改运行中的 8000/5173 服务或其 DB。

#### 1. 运行中的服务（V3.0，旧版本）

| 项 | 值 |
| :--- | :--- |
| 前端 | http://127.0.0.1:5173（静态服务，当前会话 job `pwsh-f9c788e5bef146bc`） |
| 后端 | http://127.0.0.1:8000（uvicorn，当前会话 job `pwsh-c6f280eb94ae4a90`） |
| 演示账号 | `qa_lead / password123`（管理员） |
| 运行 DB | `C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/qa_platform_v3.db`（从 `backend/qa_platform.db` 复制 + seed，V3.0 初始态） |
| 前端构建 | `C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/dist`（V3.0 构建产物） |
| 静态服务脚本 | `D:/xjx/test/study/agent/.review/serve_v3.mjs`（副本在 `handoff-v3.1/tools/serve_v3.mjs`） |
| 演示初始态 | 9 条用例 / 8 接口 / 10 模块；应测 9、已完成 3、未完成 6 |

**重要**：上述临时目录与后台 job 属于当前会话，可能随会话结束/环境清理而消失；见 `05` 的重建步骤。V3.1 草稿**未构建/未部署**，所以当前页面仍是 V3.0。

#### 2. Git 状态

- 仓库：`D:/xjx/test/study/agent/qa-platform-local`；分支 `feature/v3.0-implementation`；HEAD=`f5e51a0`（V3.1 无 commit）。
- 工作区同时包含 **V3.0 首轮未提交改动** 与 **V3.1 草稿**；未 commit、未 push。
- 沙箱内 `git add` 报 `Unable to create .../.git/index.lock: Permission denied`；提权 commit 审批超时。因此 Git 提交需在正常权限终端或授权后执行。
- 根 `README.md` 已加入“V3.1 预案（评审中）”指针（当前实际状态）；根 `CHANGELOG.md` 的 V3.1 条目尚未添加（此前过早添加的 3.1.0 已回退）。
- **不要**执行 `git checkout .` / `git reset --hard` / 无差别删除未跟踪文件：会同时丢掉 V3.0 与 V3.1。

#### 3. 已完成/已实测（草稿，隔离环境）

#### 3.1 静态检查
- 后端 **Python AST 语法：11 个草稿/相关文件全部 OK**：main.py、entities.py、v3.py、v3_ai.py、v3_public.py、v3_exec.py、v3_triage.py、v3_adapters.py、v3_seed.py、v3_mcp_server.py、test_v3_workbench.py。
- 前端 **SFC 编译检查：18 个相关 Vue 文件全部 OK**（parse + compileScript + compileTemplate），包括 V3BodyEditor、V3DataPanel、V3FailureReportDialog、V3LogCaptureSwitch、V3Inspector、V3InterfaceDialog、V3DbWorkbench、V3CasesView、V3AiMcpView、V3ToolboxView、V3WorkbenchView、Schedules/Perf/Suites/Defects、MainLayout。
- 前端 **`vue-tsc --noEmit`：exit 2，8 个错误**（精确清单见 07 第 2 条）：V3DbWorkbench 1、V3FailureReportDialog 6、V3ToolboxView 1。

#### 3.2 后端测试（仓库草稿，TestClient + 临时 DB）
- 命令：`backend/tests/test_v3_workbench.py`（`-p no:cacheprovider`，`PYTHONDONTWRITEBYTECODE=1`）→ **4 passed**。
- 覆盖：V3 工作区种子（**10 条用例/8 接口/10 模块**、初始 **10/3/7**）、人工标记/空阻塞 400、日报 tester/module 过滤、只读 SQL 守卫（DELETE/多语句 400、合法 SELECT 返回 20 用户）、adapters 注册表（ready/beta + jmeter/scheduler/webhook/jenkins/screenshot reserved + jmeter 契约）、PUT 归一化（文档变更保留调试态、行为变更需重调试、已通过用例数据变更 needs_retest）。
- 说明：V3.0 基线时 `test_v2_workspace.py` 4 passed；V3.1 草稿阶段**尚未重跑 V2 回归**（需接手后补）。`test_e2e_platform.py` 在沙箱因删除仓库内旧 `backend/test_qa_platform.db` 被拒而无法收集（环境限制，非代码结论）。

#### 3.3 隔离端口 8010 的 API 冒烟（草稿后端）
环境：复制 `backend/qa_platform.db` 到独立临时目录 `.../qa-v3-demo/handoff-probe/probe.db`，跑 `seed_v3_demo.py`，把 probe DB 中 env base_url 改为 `http://127.0.0.1:8010`，另起 uvicorn 于 **8010**（不碰 8000/5173）；probe 已停止。

已观测结果：
- `reset-demo` + workspace：**10 用例 / 8 接口 / 10 模块**；日报 **10 / 3 / 7**；`case-010` 初始 not_started；queryOrder 覆盖断言为 `status_code 200` + `jsonpath $.data.status = CANCELLED`（label 故意写错）。
- `GET /v3/adapters` 200：components `[log_capture, db_readonly, evidence_defect, ai_mcp]`；adapters `[jmeter, scheduler, webhook, jenkins, screenshot]` 全部 `reserved`；jmeter phase P1 + input/output 契约。
- `GET /v3/ai-mcp/manifest` 200：tools 7 个（4 只读 + 3 提案：`v3_get_workspace_summary/v3_list_interfaces/v3_list_cases/v3_get_case/v3_create_case_proposal/v3_list_proposals/v3_get_proposal`）；**无 apply/approve/delete/update 工具**；safety `allow_delete=false`、`human_approval_required=true`。
- **case-001** batch：`passed 2/2`；`execution_logs = 153`；phases 含 assertion/complete/extract/node/request/response/row/run/sql；levels info/warn；`run_meta={trace_id: v3-1edd2e54e54b, actor_name: qa_lead, env_name: LOCAL, capture_logs: true}`；`failure_analysis.overall=None`；脚本断言日志不含明文 `Bearer `（若出现应伴随 `******`）。
- **case-010 原种子运行失败（阻塞 bug）**：`POST run` 返回 400，`detail=变量引用校验失败：节点 payOrder 只能引用祖先节点的输出（当前引用了 createSubs/createUser）；节点 queryOrder ...`。原因：`case-010` aliases 为 `createUser/verifyRealName/createSubs/payOrder/queryOrder`，而 `FULL_EDGES` 中 createSubs→payOrder 经过 `pushCoupon`，少了中间节点导致图断开/祖先校验失败。**这是种子数据 bug，不是引擎误判**。
- **probe-only 临时补图后 case-010**（把 case-004 的编排复制给 case-010 并保留错误断言）：`failed`、`failed_rows=1`、`execution_logs=59`、`failure_analysis.overall.category=functional_bug`；`failures=[queryOrder / functional_bug / 业务断言未通过（HTTP 200）]`；reason 明确 `JSONPath $.data.status: expected CANCELLED, got PAID`；`trace_id/actor/capture_logs` 正常。
- **capture_logs=false**：同一用例运行 `execution_logs=[]`、`run_meta.capture_logs=false`、`failure_analysis` 仍正常（functional_bug）。
- **AI-MCP demo-proposal**：200 pending；提案前后 workspace 用例数/内容不变；approve 200 → 新用例 `case-ai-2123b354`；cases 10→11；interfaces 与既有 cases 逐项不变；重复 approve → **409**；另建提案 reject → 200 `rejected`。
- 说明：probe 结束时已 `reset-demo`；probe 服务已 kill，未影响 8000/5173；`handoff-probe/probe.db` 留在临时目录。

#### 3.4 其他已完成（文档/脚手架）
- `docs/v3/` 重组：`v3.0/` 归档、`v3.1/` 评审包、PRD 归档；根 README 加 V3.1 预案指针；V3.1 的“已落地”表述已回退。
- 后端脚手架：V3AiProposal 模型、v3_ai/v3_public 路由注册、v3_adapters 注册表、case-010 种子（有上述 bug）、test_v3_workbench 更新（4 passed）、v3_exec/v3.py 日志与分类、v3_ai 提案/审批、v3_mcp_server。
- 前端脚手架：client API 方法、store `logCaptureEnabled`/`hydrateLatestRun`/`capture_logs`、router `/ai-mcp` `/toolbox`、MainLayout 新导航与“测试套件（回归集）”、V3LogCaptureSwitch、V3BodyEditor、V3CasesView 规模化、V3DataPanel 执行日志/失败分析、V3FailureReportDialog、v3Evidence、V3AiMcpView、V3ToolboxView/V3DbWorkbench、Schedules/Perf/Suites 说明条（后几项来自子任务，未验证）。
- 辅助脚本：`handoff-v3.1/tools/`（smoke_v31、probe_continue、serve_v3、vite.v3.config 等）。

#### 4. 明确尚未验证/未完成（不要当作已交付）

- 前端 **未构建**（V3.1 dist 不存在）、**未做浏览器走查**；UI 交互、暗色、响应式、兼容性未知。
- `V3FailureReportDialog` 与 V2 缺陷中心联动（v2 sync、模块映射、缺陷创建、证据快照、`/defects?focusBugId`）**未实测**；`vue-tsc` 有 8 个错误要修。
- 权限与安全负向测试未做：viewer 不能提案、非 admin/owner 不能审批、creator 驳回规则、恶意 payload（环/重复别名/动态 SQL/超大节点/未知接口）、重复审批、日志脱敏断言（目前仅 smoke 中粗略检查）。
- `v3_mcp_server.py` 未运行测试（initialize/tools/list/tools/call/错误处理）；尚无 `test_v3_ai_mcp.py`、`test_v3_triage.py`。
- V2 回归未在本草稿状态重跑；旧套件/巡检/性能页面修改后的真实交互未验证。
- `case-010` 种子 bug 未修（见 07 第 1 条）；文档中 case-010 节点数（预案写 5）需按修复后更新。
- 文档：`docs/v3/v3.1/03-implementation-notes.md` 是占位；`04-retrospective.md` 是草稿；根 README/CHANGELOG/docs 状态需收尾；`docs/v3/v3.0/implementation.md` 仍写 9 条用例（V3.0 归档，可保留并注明 V3.1 为 10 条）。
- 演示：当前运行仍是 V3.0（9 用例）；V3.1 reset 后应为 10/3/7，尚未部署到 5173/8000；未做干净状态重置与重启验证。
- Git：未 commit/push；README/CHANGELOG 需在完成后统一提交说明。

#### 5. 关键环境/路径

- 仓库：`D:/xjx/test/study/agent/qa-platform-local`
- 文档：`docs/v3/`；V3.1 评审包：`docs/v3/v3.1/`；交接包：`handoff-v3.1/`
- Python venv：`D:/xjx/test/Gemini-data/QA-xx-Platform/.venv/Scripts/python.exe`
- Node：`D:/xjx/nodejs/node.exe`（`node` 不一定在 PATH；沙箱外通常可用）
- 当前临时 DB：`C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/qa_platform_v3.db`
- 当前 dist：`C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/dist`
- 原始基线 DB：`backend/qa_platform.db`（含项目 1 / 环境 1 LOCAL / 原 admin 等；未写入 V3.1）
- 当前服务 job：backend `pwsh-c6f280eb94ae4a90`、frontend `pwsh-f9c788e5bef146bc`（会话结束可能消失）

#### 6. 相关诊断脚本/文件

- `handoff-v3.1/tools/smoke_v31.py`：完整 API 冒烟（默认 8000；可改 base 为 8010 做隔离测试）；**注意它开头会 reset-demo，建议只在隔离 DB/明确要重置时运行**。
- `handoff-v3.1/tools/probe_continue.py`：在隔离 probe（8010）中临时修 case-010 图后继续测 AI-MCP/日志（**不要对生产/演示 8000 运行**，里面有临时改图/审批）。
- `handoff-v3.1/tools/serve_v3.mjs`：静态 dist + `/api` 代理到 8000。
- 诊断用的临时 probe DB：`.../qa-v3-demo/handoff-probe/probe.db`（可随时删除）。

---

#### 04 · 代码地图、契约与草稿清单

> 代码在仓库 `qa-platform-local/`；本交接文件夹不复制全部源码（避免与仓库不一致）。下表路径均相对仓库根。

#### 1. 技术架构（V3）

- 后端：FastAPI + SQLAlchemy async + SQLite（`QA_DATABASE_URL`，如 `sqlite+aiosqlite:///...`）+ httpx 执行引擎；JWT 鉴权；入口 `backend/app/main.py`。
- 前端：Vue 3 + TypeScript + Vite + Element Plus + Pinia + ECharts；入口 `frontend/src/main.ts`，路由 `frontend/src/router/index.ts`，布局 `frontend/src/layout/MainLayout.vue`。
- 数据隔离：V3 工作区在 `v3_workspaces.payload`（模块/接口/用例/编排/数据）；运行记录 `v3_runs`；事件 `v3_case_events`；日报由事件回放；V2 数据仍在 `workspace_v2`（V2 缺陷/研判/旧用例/套件/巡检等），V3 转缺陷写入 V2 的 defects/triage（同一缺陷中心 `/defects`）。
- 演示靶场：`backend/app/api/v1/demo_v3.py`（`/api/v1/demo/v3/*`），写 `v3_demo_*` 表；V3 引擎通过环境 `base_url`（LOCAL=http://127.0.0.1:8000）调用。
- V2 旧模块继续保留：`/legacy/test-cases`、`/legacy/api-cases`、`/ui-cases`、`/perf`、`/schedules`、`/suites`、`/defects`、`/reports`、`/users`。

#### 2. V3.1 相关文件与状态

#### 2.1 后端
| 文件 | 大小 | 状态/说明 |
| :--- | :--- | :--- |
| `backend/app/models/entities.py` | 24K | 新增 `V3AiProposal`（提案表）；其余 V3 模型为 V3.0。语法 OK；测试可建表。 |
| `backend/app/main.py` | 2K | 注册 `v3_ai`、`v3_public`；V3.0 已注册 v3/demo_v3。语法 OK。 |
| `backend/app/api/v1/v3.py` | 30K | 运行端点支持 `capture_logs` + `run_meta`/trace_id + 日志/失败分析写入 summary；`_serialize_run` 顶层返回；V3.0 其余端点保留。**probe 通过**。 |
| `backend/app/services/v3_exec.py` | 68K | 执行引擎 + 阶段执行日志采集 + `capture_logs` + `run_meta`；不改执行语义。**probe 通过**（case-001 2/2、case-010 补图后失败分类正常）。 |
| `backend/app/services/v3_triage.py` | 42K | 新增：失败分类 `classify_failure` / `analyze_run_failures`、标签/优先级/建议/日志摘录；**缺独立测试**。 |
| `backend/app/api/v1/v3_ai.py` | 86K | 新增：manifest/proposals/approve/reject/demo-proposal；probe 核心流程通过；**缺权限/恶意 payload 自动化测试与代码安全复核**。 |
| `backend/app/api/v1/v3_public.py` | 1K | 新增：`GET /projects/{pid}/v3/adapters`。 |
| `backend/app/services/v3_adapters.py` | 11K | 新增：公共组件/适配器注册表（log_capture/db_readonly/evidence_defect/ai_mcp；jmeter/scheduler/webhook/jenkins/screenshot reserved+契约）。 |
| `backend/app/services/v3_seed.py` | 38K | 新增 case-010（失败研判演示）；**bug：case-010 aliases 缺 pushCoupon，种子里图无效**（见 07 第 1 条）。 |
| `backend/scripts/v3_mcp_server.py` | 70K | 新增：MCP stdio JSON-RPC server（只读 + create proposal；无 apply/delete）；**未实测**。 |
| `backend/scripts/seed_v3_demo.py` | — | V3.0 已有：创建/更新 `qa_lead/password123`（admin）。 |
| `backend/tests/test_v3_workbench.py` | 7K | 已更新：10 用例、初始 10/3/7、adapters 注册表测试；**4 passed**。 |
| `backend/tests/test_v3_triage.py`、`test_v3_ai_mcp.py` | — | **缺失，需补写**。 |

#### 2.2 前端
| 文件 | 大小 | 状态/说明 |
| :--- | :--- | :--- |
| `frontend/src/api/client.ts` | — | 已加 `getV3Adapters`、AI-MCP manifest/list/get/create/approve/reject/demo-proposal；原有 V3 方法保留。 |
| `frontend/src/stores/v3Workspace.ts` | 33K+ | 新增 `logCaptureEnabled`/`setLogCapture`、`hydrateLatestRun`（打开用例回填最近运行日志/证据）、`runActiveCase` 携带 `capture_logs`。 |
| `frontend/src/stores/v2Workspace.ts` | — | 子任务扩展 `EvidenceSnapshot` 可选字段（V3 日志/截图/分析）；**未类型检查通过前需复核**。 |
| `frontend/src/components/v3/V3BodyEditor.vue` | 20K | 新增：JSON 源码 ↔ 表单键值；类型标签/保留；SFC OK；已接入 InterfaceDialog/Inspector；**未浏览器验证**。 |
| `frontend/src/components/v3/V3InterfaceDialog.vue`、`V3Inspector.vue` | 28K/46K | 接入 V3BodyEditor；SFC OK；需验证保存/覆盖/恢复继承。 |
| `frontend/src/views/V3CasesView.vue` | 61K | 模块树筛选（el-tree-select）、分页、密度、筛选联动；SFC OK；**未浏览器验证**。 |
| `frontend/src/components/v3/V3DataPanel.vue` | 112K | 新增执行日志 Tab/筛选/复制下载/失败分析卡/转缺陷/日志开关；SFC OK；**未浏览器验证**。 |
| `frontend/src/components/v3/V3FailureReportDialog.vue` | 29K | 新增：缺陷弹窗（V2 store 映射 + SVG 快照）；**有 TS 错误（bug 可能 null、created emit 类型）**。 |
| `frontend/src/utils/v3Evidence.ts` | 73K | 新增：SVG 证据快照/V3→V2 证据映射等；需复核大小与实现。 |
| `frontend/src/views/DefectsView.vue` | 25K | 子任务加入 V3 日志/截图展示；SFC OK；需验证缺陷创建/展示/定位。 |
| `frontend/src/views/V3AiMcpView.vue` | 150K | 新增：AI 协作页（护栏/提案/审批/驳回/MCP 接入）；SFC OK；**未浏览器验证**。 |
| `frontend/src/views/V3ToolboxView.vue`、`components/v3/V3DbWorkbench.vue` | 70K/66K | 新增：公共组件页 + DB 只读查询/提取/使用；**TS 错误：Toolbox 缺 onLogCaptureChange、DbWorkbench 缺 rowJsonData**。 |
| `frontend/src/views/SchedulesView.vue`、`PerfView.vue`、`SuitesView.vue` | 18K/18K/10K | 加预留/关系说明条与文案清理；SFC OK；需确认旧功能/样式不回归。 |
| `frontend/src/components/v3/V3LogCaptureSwitch.vue` | 3K | 新增：开始/关闭提取日志公共组件。 |
| `frontend/src/router/index.ts`、`layout/MainLayout.vue` | — | 新增 `/ai-mcp`、`/toolbox` 路由与导航项；测试套件标题改“回归集”。 |
| 既有 V3.0 文件 | — | `V3WorkbenchView.vue`、`V3CaseDetailView.vue`、`V3DailyReportView.vue`、`V3Canvas.vue`、`V3Inspector`（有改）、`V3InterfaceDialog`（有改）、`v3.ts`、`v3.css` 等保留。 |

#### 3. 关键契约摘要

#### 3.1 运行响应（`POST /projects/{pid}/v3/cases/{cid}/run`、`GET /v3/runs/{id}`）
- 请求增加 `capture_logs: bool = true`。
- `run` 顶层新增：
  - `execution_logs: LogEntry[]`：`{ts, offset_ms, level: info|warn|error|debug, phase: run|row|node|request|response|assertion|sql|extract|retry|error|complete, node_id?, alias?, attempt?, message, detail?}`；`capture_logs=false` 时为空。
  - `failure_analysis: {overall: {category, category_label, title, summary, confidence, suggestions[]} | null, failures: [{row_index, row_label, node_id, alias, op_name, category, category_label, title, reason, confidence, http_status, error, suggestions[], log_excerpts[], can_retry}], counts: {category: count}}`。
  - `run_meta: {trace_id, actor_id, actor_name, trigger, env_name, base_url, mode, started_at, finished_at, capture_logs}`。
- 存储：写入 `V3Run.summary` 的 `execution_logs`/`failure_analysis`/`run_meta`（不改表结构）；`_serialize_run` 提升顶层；旧 run 默认 `[]`/`{}`。
- 分类：`functional_bug`（疑似功能缺陷）、`data_error`（疑似数据错误）、`configuration_error`（疑似配置/参数错误）、`environment_error`（疑似环境/服务异常）、`unknown`（待人工研判）；整体优先级 `functional_bug > data_error > configuration_error > environment_error > unknown`（以 `v3_triage.py` 为准，接手前复核）。

#### 3.2 AI-MCP（`/api/v1/projects/{pid}/v3/ai-mcp/*`）
- `GET /manifest`：工具/安全规则/接入信息；工具 7 个（只读 + 提案），无 apply/approve/reject/delete/update。
- `POST /proposals`：`{title, requirement, proposed_case, base_case_id?, risk_notes?, source?}`；服务端规范化新用例：新 id `case-ai-xxxx`、只追加；校验接口存在/节点 1–30/别名唯一合法/边有效/无环/数据行≤20/强制静态数据/未知或危险字段清理。
- `GET /proposals`、`GET /proposals/{id}`。
- `POST /proposals/{id}/approve`：admin 或项目 owner；pending→applied；重新校验接口；仅 append 新用例 + 写 `v3_case_events(source="ai")` + `before_snapshot`/审计；重复 409。
- `POST /proposals/{id}/reject`：admin/owner/提案人；不改工作区。
- `POST /demo-proposal`：`{requirement, base_case_id?, title?}`；克隆现有用例为离线演示提案（非大模型）。
- 提案表：`v3_ai_proposals`（id, project_id, title, requirement, status, source, base_case_id, proposed_case, risk_notes, validation, created_by/name, reviewed_by/name/at, review_note, applied_case_id, before_snapshot, created_at）。
- MCP server：`backend/scripts/v3_mcp_server.py`；环境变量 `QA_API_BASE`（默认 `http://127.0.0.1:8000/api/v1`）、`QA_TOKEN`、`QA_PROJECT_ID`（默认 1）；MCP stdio JSON-RPC（initialize/tools/list/tools/call）；工具：`v3_get_workspace_summary`、`v3_list_interfaces`、`v3_list_cases`、`v3_get_case`、`v3_create_case_proposal`、`v3_list_proposals`、`v3_get_proposal`。

#### 3.3 公共组件/适配器（`GET /projects/{pid}/v3/adapters`）
- `components`: `log_capture`(ready), `db_readonly`(ready), `evidence_defect`(ready), `ai_mcp`(beta)，含 entry/contract/reuse。
- `adapters`: `jmeter`(reserved/P1, input/output/extension_points/security)、`scheduler`(reserved/P1)、`webhook`(reserved/P1)、`jenkins`(reserved/P1)、`screenshot`(reserved/P1)。
- 页面：`/toolbox`（公共组件页）与 Schedules/Perf/Suites 顶部说明条；均为“提醒+契约”，不执行真实 JMeter/调度/截图。

#### 3.4 缺陷证据（V2 联动）
- 复用 `useV2WorkspaceStore().createDefectFromEvidence(params)` 与 `persist()`；EvidenceSnapshot 扩展字段（可选）：`source: "v3"`、`v3RunId`、`v3CaseId`、`v3NodeAlias`、`failureCategory`、`failureReason`、`logs`、`screenshots[{label,mime,dataUrl}]`、`runMeta`、`userInfo`。
- V3 模块 → V2 模块映射（当前草稿逻辑在 `v3Evidence.ts` / 缺陷弹窗中；创建/复用 `v3-<rootId>` 模块；开发责任人映射；保证 bugCode 不使用 GEN）。
- 交互：执行日志失败分析 → 转缺陷弹窗 → 创建后跳转 `/defects?focusBugId=...`；DefectsView 证据区展示 V3 日志/截图。**待在浏览器确认并补测试。**

#### 3.5 前端路由与导航
- 新增 `/ai-mcp`、`/toolbox`；主导航“自动化测试”组新增“AI 协作（MCP）”“公共组件”；“测试套件”→“测试套件（回归集）”。
- 现有 V3 路由：`/test-cases`、`/test-cases/:id`、`/orchestration`、`/daily-report`；旧 `/api-cases` → `/legacy/api-cases`。

#### 4. 构建/沙箱相关文件与补丁（重要）

- **正常环境**：`cd frontend && npm install && npm run dev`（或 `npm run build`）；标准 `vite.config.ts` 即可。
- **本次沙箱环境**（esbuild 子进程被限制）：使用过一套**本地绕过方案**，改动只存在 `node_modules`（不在 git 中）与临时配置：
  - `node_modules/@vitejs/plugin-vue/dist/index.mjs`：把 `<script lang="ts">` 的 `transformWithEsbuild` 替换为 TypeScript `transpileModule`；
  - `node_modules/vite/dist/node/chunks/dep-Cohbwjf9.js`：`optimizeSafeRealPathSync` 跳过 `exec("net use")`；`replaceDefine` 改用纯 JS 替换；
  - 临时配置 `frontend/vite.v3.config.mjs`（已从仓库删除；副本在 `handoff-v3.1/tools/vite.v3.config.mjs`）：`esbuild: false`、`optimizeDeps.noDiscovery`、自定义 post TS 转译插件、`build.outDir = process.env.V3_OUT_DIR`；
  - 构建命令：`cd frontend; $env:V3_OUT_DIR="<dist>"; node node_modules/vite/bin/vite.js build --configLoader native --config vite.v3.config.mjs`；
  - 静态服务：`tools/serve_v3.mjs`（读取 `V3_DIST` 或 `os.tmpdir()/qa-v3-demo/dist`；`/api` 代理到 8000）。
- 正常环境 `npm install` 会覆盖 node_modules 补丁（这是期望行为）；若在本次同一沙箱继续，需保留上述补丁并重新创建配置。**不要把这些补丁/临时配置提交到仓库**。

#### 5. 工作区文件状态（供核对）

- 根 `git status` 中 **V3.0 未提交**：`backend/app/core/config.py`（VERSION=0.3.0）、`database.py`（V3 demo seed users）、`main.py`、`models/entities.py`、`api/v1/demo_v3.py`、`v3.py`、`services/v3_*`、`frontend/src/...` V3 页面/组件/store/utils/styles、`docs/07-v3-workbench.md`、`docs/v3/`、`handoff-v3.1/` 等。
- 其中 **V3.1 草稿新增/改动** 见第 2 节与 07；`backend/app/api/v1/v3.py`、`v3_exec.py`、`v3_seed.py`、`entities.py`、`test_v3_workbench.py`、`frontend/src/api/client.ts`、`stores/v3Workspace.ts`、`stores/v2Workspace.ts`、`router/index.ts`、`layout/MainLayout.vue`、`V3InterfaceDialog.vue`、`V3Inspector.vue`、`V3CasesView.vue`、`V3DataPanel.vue`、`DefectsView.vue`、`PerfView.vue`、`SchedulesView.vue`、`SuitesView.vue` 等已含 V3.1 修改（混合状态）。
- **没有**把 `handoff-v3.1/` 之外的新文件放进 git 暂存区；无 commit。`docs/v3/v3.1/03-implementation-notes.md` 与 `04-retrospective.md` 待更新。
- 参考文档副本：`handoff-v3.1/reference/`；工具：`handoff-v3.1/tools/`。

---

#### 05 · 环境、启动、构建、测试与交付指南

> 路径按本机示例；如在其他机器/环境，按实际 Python/Node 路径替换。所有命令在 PowerShell 下给出（Windows）。

#### 1. 关键路径

- 仓库：`D:/xjx/test/study/agent/qa-platform-local`
- Python（本机已有依赖的 venv）：`D:/xjx/test/Gemini-data/QA-xx-Platform/.venv/Scripts/python.exe`
- Node：`D:/xjx/nodejs/node.exe`（也可用 PATH 中的 `node`）
- 演示 DB 建议用临时目录副本，不要直接写 `backend/qa_platform.db`。
- 当前会话临时目录：`C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/`（`qa_platform_v3.db`、`dist/`、`handoff-probe/probe.db`）；可能随会话丢失。

#### 2. 准备演示数据库（新环境/重启后）

```powershell
Set-Location D:\xjx\test\study\agent\qa-platform-local
$demo = Join-Path $env:TEMP "qa-v3-demo"
New-Item -ItemType Directory -Force -Path $demo | Out-Null
Copy-Item backend\qa_platform.db (Join-Path $demo "qa_platform_v3.db") -Force
$env:QA_DATABASE_URL = "sqlite+aiosqlite:///" + ((Join-Path $demo "qa_platform_v3.db") -replace "\\", "/")
$env:PYTHONPATH = "$PWD;$PWD\backend"
$env:PYTHONDONTWRITEBYTECODE = "1"
& "D:\xjx\test\Gemini-data\QA-xx-Platform\.venv\Scripts\python.exe" backend\scripts\seed_v3_demo.py
```

- `backend/qa_platform.db` 含项目 1「云管平台全链路质量演示」、环境 1「LOCAL」(base_url=http://127.0.0.1:8000)、原 admin 等；`seed_v3_demo.py` 会建齐 V3 新表（含 `v3_ai_proposals`）、20 个演示用户，并创建/更新 `qa_lead/password123`（admin）。
- 若目标库没有项目/环境，可用 API 或 UI 建一个项目 + 环境（base_url 指向你的后端端口）；V3 工作区在首次 GET 时自动 seed（**10 用例 / 8 接口 / 10 模块**），或调用 `reset-demo`。
- **环境 base_url 必须指向实际后端端口**；若后端跑在 8010，把环境 base_url 改为 `http://127.0.0.1:8010`，否则运行链接口/SQL 会打到别的 DB。
- 不要直接用原 `backend/qa_platform.db` 做演示；保持它作为基线（测试隔离/重建方便）。

#### 3. 启动后端（V3.1 完成后 / 当前草稿）

```powershell
Set-Location D:\xjx\test\study\agent\qa-platform-local
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPATH = "$PWD;$PWD\backend"
$env:QA_DATABASE_URL = "sqlite+aiosqlite:///C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/qa_platform_v3.db"
& "D:\xjx\test\Gemini-data\QA-xx-Platform\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- 重启：停止旧 uvicorn 进程（本会话后台 job：`pwsh-c6f280eb94ae4a90`；或按端口 8000 查找 PID 结束），再启动；启动后检查 `http://127.0.0.1:8000/api/v1/auth/login` 或 `http://127.0.0.1:8000/health`（若存在）。
- 当前运行中的 8000 是 V3.0 旧进程；代码更新后必须重启才能加载新路由/新种子（但要先完成构建与验证）。

#### 4. 启动前端（正常环境，推荐给 GPT/用户本机）

```powershell
cd D:\xjx\test\study\agent\qa-platform-local\frontend
npm install
npm run dev      # 默认 5173，/api 代理到 8000；如端口占用加 -- --port 5173
# 或构建：npm run build（产物 frontend/dist；需用静态服务器 + /api 反向代理）
```

- 访问 `http://127.0.0.1:5173`；登录页可“填入演示账号”：`qa_lead / password123`。
- 正常环境不需要沙箱绕过；`npm install` 会重置 node_modules 补丁。

#### 4.1 若仍在本次沙箱（esbuild 受限）
- 当前 `frontend/node_modules` 已打补丁（plugin-vue TS 转译、Vite realpath/define 绕过）；**不要 npm install**，保留补丁。
- 将 `handoff-v3.1/tools/vite.v3.config.mjs` 复制到 `frontend/vite.v3.config.mjs`（临时，构建后删除）。
- 构建命令：
```powershell
Set-Location D:\xjx\test\study\agent\qa-platform-local\frontend
$env:V3_OUT_DIR = "C:\Users\ADMINI~1\AppData\Local\Temp\dsh-iD2YQQ\qa-v3-demo\dist"
node node_modules\vite\bin\vite.js build --configLoader native --config vite.v3.config.mjs
```
- 静态服务（V3.1 dist 构建后）：
```powershell
$env:V3_DIST = "C:\Users\ADMINI~1\AppData\Local\Temp\dsh-iD2YQQ\qa-v3-demo\dist"
& "D:\xjx\nodejs\node.exe" "D:\xjx\test\study\agent\qa-platform-local\handoff-v3.1\tools\serve_v3.mjs"
```
- 当前会话的静态前端 job：`pwsh-f9c788e5bef146bc`（旧 dist）；重新构建后可直接刷新（同路径读取新 index）或重启该 job。

#### 5. 运行测试

#### 5.1 后端（推荐隔离临时 DB；不污染运行中的演示 DB）
```powershell
Set-Location D:\xjx\test\study\agent\qa-platform-local
$env:PYTHONDONTWRITEBYTECODE = "1"
& "D:\xjx\test\Gemini-data\QA-xx-Platform\.venv\Scripts\python.exe" -m pytest backend\tests\test_v3_workbench.py -q -p no:cacheprovider
# 待补：test_v3_triage.py / test_v3_ai_mcp.py
# V2 回归（可设置独立 QA_DATABASE_URL 临时 DB；test_v2_workspace 使用 setdefault，可被环境变量覆盖）：
$env:QA_DATABASE_URL = "sqlite+aiosqlite:///C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/v2_compat_test.db"
& "D:\xjx\test\Gemini-data\QA-xx-Platform\.venv\Scripts\python.exe" -m pytest backend\tests\test_v2_workspace.py -q -p no:cacheprovider
# test_e2e_platform.py 会强制使用 backend/test_qa_platform.db；正常环境可运行，本会话沙箱因文件权限无法自动 unlink（不是代码回归）。
```

- 已确认：`test_v3_workbench.py` **4 passed**（草稿）。V3.0 时 `test_v2_workspace.py` 4 passed；V3.1 完成后需重跑。
- `test_v3_workbench.py` 在 import app 前设置自己的临时 DB，无需手改仓库 DB。

#### 5.2 前端/构建检查
```powershell
cd D:\xjx\test\study\agent\qa-platform-local\frontend
node node_modules\vue-tsc\bin\vue-tsc.js --noEmit   # 目标：0 错误；当前 8 个（见 07）
# 正常环境：npm run build；沙箱见 4.1
```

#### 5.3 API 冒烟（V3.1）
- `tools/smoke_v31.py`：覆盖 reset → workspace(10/8/10, 10/3/7) → adapters → manifest → case-001（2/2+日志）→ case-010（失败分类）→ capture_logs=false → run detail → AI demo/approve/re-approve 409/非法提案 400/reject → reset。**脚本开头会 reset-demo，建议只在隔离 DB/明确要重置时运行**。
- 隔离验证方法（推荐先做）：复制 DB 到 `.../handoff-probe/probe.db`，改 env base_url 为 8010；另起 uvicorn `--port 8010`；把 smoke base 改为 `http://127.0.0.1:8010/api/v1`，先修 case-010；或直接跑 `tools/probe_continue.py` 体验“临时补图→日志/分类/AI 提案”。本次已实测结果见 03。
- 注意：`smoke_v31.py` 目前在 case-010 处会因种子 bug 失败；修好种子（07 第 1 条）后再跑。

#### 5.4 MCP server 验证
```powershell
# 取得 JWT：POST http://127.0.0.1:8000/api/v1/auth/login {"username":"qa_lead","password":"password123"} → data.access_token
$env:QA_API_BASE = "http://127.0.0.1:8000/api/v1"
$env:QA_TOKEN = "<JWT>"
$env:QA_PROJECT_ID = "1"
& "D:\xjx\test\Gemini-data\QA-xx-Platform\.venv\Scripts\python.exe" backend\scripts\v3_mcp_server.py
```
- 通过 MCP Client（Claude Desktop/Cursor 等）或逐行 JSON-RPC 输入测试：`initialize` → `tools/list` → `tools/call`（如 `v3_list_cases`、`v3_create_case_proposal`）；确认结果不含 apply/delete 工具。
- 脚本应只把 JSON-RPC 输出到 stdout，日志走 stderr；注意不要在 shell 里被其他输出污染。

#### 5.5 浏览器验收（建议用 Playwright MCP / CUA / 手工）
1. 登录 `qa_lead/password123`；检查工作台默认 case-001。
2. **请求体**：打开接口维护（编辑 createSubs）与节点检查器（createSubs）：切“表单键值”，看 plan/quantity 两行；改 quantity/加字段/删除；切回 JSON，确认 quantity 仍为数字；非法 JSON 切表单被阻止；保存/失焦生效；恢复继承正常。
3. **用例库**：模块树搜索筛选、分页控件、每页条数、密度切换；新建/编辑/删除/去编排不回归；用例多时（可临时造数据或审核逻辑）无空白页/越界。
4. **case-001**：批量运行通过；日志/执行日志正常；queryOrder 反向点亮；日报更新。
5. **case-010**：打开并批量运行 → 失败定位 queryOrder → 执行日志（traceId/用户/环境/阶段/筛选/复制/下载）→ 失败分析（疑似功能缺陷/原因/建议）→ 转缺陷弹窗（预填、可改分类/严重级、SVG 快照预览）→ 提交 → `/defects?focusBugId=...` 可见缺陷与证据 → 旧缺陷仍在。
6. **数据错误路径**：可复制已注册手机号到 case-002 数据行运行 → 409 → 分类 data_error；确认“修正数据”引导。
7. **AI 协作**：生成演示提案 → 详情预览节点/连线/风险 → 驳回（另一条）→ 管理员批准 → 新用例追加、现有未变 → 打开新用例编排；非管理员（tester/viewer）提案/审批权限提示与 403 行为。
8. **公共组件**：日志开关状态与执行日志一致（关闭后运行无日志）；DB 只读：查询/提取/使用（复制 JSON/CSV/SQL、写入当前用例静态数据、设为动态提取、复制 SQL 断言）；适配器/预留（JMeter 契约、状态 reserved）可见；跳转 Schedules/Perf/Suites 查看说明条；旧功能可用；暗色快查。
9. 控制台 0 error；响应式/长文本基本检查。

#### 6. 重置与清理

- **V3 reset**：UI“更多→重置演示数据”或 `POST /api/v1/projects/1/v3-workspace/reset-demo`。会重置 V3 workspace、运行/事件与演示靶场会员/订单/券；**不会清 V2 缺陷中心**（V3 转缺陷写入 v2 workspace，会保留）。
- 因此最终干净演示建议：先重置 V3；若之前创建过 V3→V2 缺陷，需用新鲜 DB 副本/恢复 V2 workspace，否则缺陷中心仍留着测试缺陷（可作为演示证据，但需说明）。
- V2 基线 DB 的缺陷/triage 初始数据是 V2 演示种子；不要为了清 V3 测试而清空 V2 全部数据。
- `handoff-probe/probe.db` 可删；临时目录丢失后按第 2 节重建。

#### 7. Git 提交/推送（正常权限环境）

```powershell
Set-Location D:\xjx\test\study\agent\qa-platform-local
git status --short                   # 先核对：V3.0 + V3.1 + docs + handoff
git add -A
git commit -m "feat(v3.1): V3.1 iteration (docs, body editor, safe AI-MCP, execution logs/triage, public components, case library scale)"
git push -u origin feature/v3.0-implementation
```

- 提交前确认不含：`node_modules/`、`dist/`、`*.db*`、`backend/test_qa_platform.db*`、临时 `vite.v3.config.mjs`、`.review/` 临时脚本、Token/密钥、会话临时路径下的产物。
- `handoff-v3.1/` 是否提交可按用户偏好：建议提交（交接/复盘资料）；不要把临时 probe DB 放进去。
- 当前沙箱无法写 `.git/index.lock`；不要用 `git checkout .` 清理，原因见 03。
- 若在正常环境能运行旧 E2E（`test_e2e_platform.py`）与安全测试，一并执行并写入 03。

#### 8. 常见问题排查

- **登录 401/账号不存在**：确认当前 DB 是否已有 `qa_lead`（跑 `seed_v3_demo.py`）；不要误用原 DB 未创建的演示账号。
- **运行报连接错误/落库断言失败**：检查环境 `base_url` 是否指向当前后端端口；确保演示靶场由同一后端实例/DB 提供服务。
- **页面 404 或无新功能**：确认前端是 V3.1 构建并刷新；旧静态 dist 不会自动更新；后端需重启加载新路由。
- **Vite 构建 esbuild EPERM**：沙箱限制；用 tools/vite.v3.config.mjs + 补丁，或到正常环境 `npm run build`。
- **case-010 报变量祖先错误**：种子图缺 pushCoupon；按 07 第 1 条修。
- **测试/服务端口冲突**：用 8010 做隔离 probe；最终演示切回 8000/5173 并确认环境 base_url。
- **Playwright 截图/MCP**：本会话 Playwright MCP 可用（`mcp__playwright__browser_*`）；若新环境无浏览器，至少用 API 冒烟 + 手工清单并明确未验证项。

---

#### 06 · 验收清单与安全红线

#### 1. 功能验收清单

#### A. 文档与复盘（点 ①）
- [ ] `docs/v3/` 结构清晰：V3.0 归档 + V3.1 评审/实现记录 + PRD；`v3.1/03-implementation-notes.md` 回填实际实现/测试/浏览器证据；`04-retrospective.md` 更新为真实复盘（不是草稿）。
- [ ] 根 README 的 V3.1 状态与 CHANGELOG 的 V3.1 条目与最终实现一致；`handoff-v3.1/` 状态注明已交付/已归档。
- [ ] 用户原话/6 点需求/决策/开放问题保留；不篡改历史记录，后续修正在新条目补充。

#### B. 请求体 JSON↔表单（点 ②）
- [ ] 接口维护弹窗与节点检查器均显示“表单键值 / JSON 源码”切换；默认 JSON 源码，原版能力保留。
- [ ] 表单可增删键值行；空键忽略/重复键提示/空值保留；空 body 空态。
- [ ] 类型保持：`quantity: 1` 仍 number；true/false/null、对象/数组不丢；新增字段默认字符串；对象/数组值合法 JSON 解析；非法 JSON/顶层数组切表单被阻止并提示。
- [ ] 接口保存后重开一致；节点覆盖/失焦应用/恢复继承/恢复默认正常；raw/none 不受影响；变量 `{{...}}` 原文不破坏。

#### C. AI-MCP 安全协作（点 ③）
- [ ] `GET /v3/ai-mcp/manifest` 列出 7 个工具（只读+提案），**无 apply/approve/reject/delete/update**；安全字段正确。
- [ ] `POST /proposals` 创建后工作区完全不变；非法 payload 被拒/清洗：未知接口、环、重复别名、非法别名、节点 0/超 30、数据行超 20、动态提取（强制静态/禁用）、未知/危险字段；字段限制符合契约。
- [ ] 权限：viewer 不能创建提案；tester 可创建但**不能审批**（除非项目 owner）；admin/owner 可审批；提案人可驳回自己的；非提案人/非 owner 驳回被拒（按实现契约验证并在测试中固定）。
- [ ] 审批：仅 pending；重新校验引用接口；只追加 1 条新用例；既有接口/用例逐项不变（以深比较验证）；写事件/审计/before_snapshot；重复审批 409；新 id 冲突重试；拒绝不改工作区。
- [ ] `demo-proposal` 克隆 base case 生成 pending 提案（离线演示；文案明确非大模型）；不修改 base。
- [ ] MCP server：initialize/tools/list/tools/call；只读工具与 create proposal 正常；错误/未知工具返回 JSON-RPC error；stdout 仅 JSON-RPC；绝对不调用 approve/delete。
- [ ] `/ai-mcp` 页面：护栏、工具/接入命令复制、演示提案、列表/筛选、详情（节点/连线/数据/风险/仅追加声明）、审批二次确认、驳回、权限提示/403、批准后刷新 store 并打开新用例；控制台 0 报错。

#### D. 定时巡检 / JMeter / 测试套件（点 ④）
- [ ] `/toolbox#adapters` 与 `GET /v3/adapters` 展示 ready 组件与 reserved 适配器（jmeter/scheduler/webhook/jenkins/screenshot）；JMeter 输入/输出/扩展点/安全提示完整；reserved 明确“不执行真实能力”。
- [ ] SchedulesView：V2 巡检仍可用；新增 P1 预留说明与 `/toolbox#adapters` 链接；无新的假可用按钮；旧表单/CRUD/立即运行不回归；文案清理（无 emoji/图书馆感）。
- [ ] PerfView：内置压测/报告/Locust 导出仍可用；新增 JMeter 预留说明条；不引入 Java/JMeter 依赖。
- [ ] SuitesView：标题/说明体现“回归集”，解释与自动化编排互补；旧套件 CRUD/运行不回归；导航“测试套件（回归集）”。

#### E. 用例库规模化（点 ⑤）
- [ ] 模块搜索树：可搜索模块名/路径、父子包含语义正确、清除正常、显示节点用例数；样式与页面协调。
- [ ] 分页：默认 12，可选 12/24/48/96；筛选/排序/切项目回第 1 页；删空/筛选缩小越界自动回退；无空白页；页码/总数/范围显示正确；移动端不溢出。
- [ ] 密度切换：舒适/紧凑有效且保留关键信息；默认舒适；视觉不劣化。
- [ ] 原功能不回归：统计条、状态/优先级/关键词/排序、新建/编辑/删除、查看详情、去编排、权限、空态/加载/错误、暗色。
- [ ] 大数据检查：临时 ≥120 用例 / ≥40 模块或至少逻辑验证分页/树选性能（可用临时脚本/数据，完成后恢复）。

#### F. 执行日志 / 失败分类 / 缺陷 / 公共组件（点 ⑥）
- [ ] 引擎执行日志：run/row/node/attempt/request/response/assertion/sql/extract/retry/error/complete 阶段可观测；traceId/actor/env/耗时齐全；日志脱敏（无明文 token/cookie/password）；`capture_logs=false` 无日志且执行语义不变；旧 run 兼容；`GET /v3/runs/{id}` 返回日志/分析。
- [ ] 失败分类：functional_bug / data_error / configuration_error / environment_error / unknown 规则可解释；overall 优先级与 counts 正确；case-010 为 functional_bug/queryOrder；数据错误（如重复手机号 409）为 data_error；配置错误（缺变量/提取器/只读 SQL/非预期 401/403/404）与环境错误（超时/5xx）有测试夹具。
- [ ] 执行日志 Tab：切换、自动展开、trace/用户/环境/进度、级别/节点/关键字筛选、复制/下载、空态/未开启提示、日志量大仍可用；原有数据/运行日志 Tab 不回归。
- [ ] 失败分析卡：分类配色/原因/建议/日志摘录/节点定位/重跑；功能缺陷→转缺陷主按钮；数据错误→修正数据主按钮+仍可转缺陷；不自动建单。
- [ ] 缺陷弹窗：预填/可改分类/严重级/标题/描述；SVG 现场快照预览；提交去重；v2 sync/ensure 模块/映射/证据字段正确；旧缺陷/triage 不丢；成功后跳转 `/defects?focusBugId`；DefectsView 展示 V3 日志摘要与截图；`/defects` 旧功能不回归。
- [ ] 公共组件页 `/toolbox`：日志开关与工作台状态一致；DB 只读查询/提取/使用（复制 JSON/CSV/SQL、写入当前用例静态数据、设为动态提取、复制 SQL 断言）正确且只读；无当前用例/无 dataFields/空结果/非法 SQL 有清晰处理；适配器区块完整；跳转正常；控制台 0 报错。
- [ ] 日志采集开关组件可开始/关闭，状态持久化，运行请求 capture_logs 生效，UI 明确显示当前状态与影响。
- [ ] 新增失败演示 case-010 可复现演示（种子修复后 6 节点），不破坏 case-001~009 行为。

#### 2. 安全红线（Do Not Weaken）

1. **AI-MCP 无删除/无直接修改既有资产/无自动审批**；审批仅 admin 或项目 owner；服务端强制，不依赖前端；提案应用只能 append 新用例；既有接口/用例不变；重复审批 409；提案强制静态数据，禁动态 SQL/超限/环。
2. **执行日志/缺陷证据脱敏**：严禁明文 Authorization/Cookie/Token/密码；保留脱敏测试；不记录本地路径/密钥。
3. **数据库只读**：`SELECT/WITH` 单语句守卫不得放宽；不提供写入口；不暴露敏感数据；演示只用合成数据。
4. **缺陷写入不覆盖 V2**：先 sync 再追加；旧缺陷/triage 不丢；写后 persist；V3 reset 不清 V2（文档已说明）。
5. **旧能力保留**：V2 用例/接口调试/UI/性能/巡检/套件/报告/用户/缺陷均可用；旧测试套件不删除；V3.0 已有能力（编排/数据/日报/证据）不回归。
6. **不伪造完成**：JMeter/调度/Webhook/CI/真实截图仍是 reserved；未验证项如实写入 03/04；不要用假数据/假按钮冒充实现。
7. **不要执行**：`git checkout .`、`git reset --hard`、无差别删除未跟踪文件；不要覆盖运行中的原 DB/基线 `backend/qa_platform.db`；不要把临时配置/DB/密钥提交。

#### 3. 待用户确认问题与默认值（无回复时用默认）

| 问题 | 默认 | 影响 |
| :--- | :--- | :--- |
| AI 审批权限 | admin 或项目 owner | 后端/测试/UI 提示 |
| 功能缺陷自动建单 | 不自动、人工确认（开关可后续加） | 缺陷弹窗与测试 |
| 测试套件路线 | 保留为回归集；未来 V3.1+ 用 V3 用例生成回归集替代旧入口 | 导航/说明文案；不删旧功能 |
| JMeter 形态 | 本轮只预留契约/注册表/页面提醒 | 不引入 Java/JMeter |
| 失败分类 | 建议分类 + 人可改 + 原始证据；不自动建单 | 分类器与 UI |
| 执行日志保留 | 随 run 存 summary（不新增表列） | 存储/接口；保留期后续 |
| 用例库增强 | 本轮树选/分页/密度；保存视图/批量/分组后续 | 页面范围 |
| 范围主线 | 按 6 点一轮落地；JMeter/调度只预留 | 计划顺序 |

#### 4. 最终交付 Definition of Done

- [ ] 代码：V3.1 功能完成；`vue-tsc` 0 错误；Vite 构建成功；后端启动无错。
- [ ] 测试：`test_v3_workbench.py` + `test_v3_triage.py` + `test_v3_ai_mcp.py` + V2 回归通过；MCP server 验证；关键安全负向测试通过。
- [ ] 验证：API 冒烟（隔离 + 最终 8000/5173）+ 浏览器全链路走查（含暗色/响应式基本检查）；记录实际证据。
- [ ] 文档：docs/v3（03 实现记录、04 真实复盘、README 状态）+ 根 README/CHANGELOG + 本交接包状态。
- [ ] 演示：干净初始态（10/3/7）可用；`qa_lead/password123`；服务运行/重建说明清晰；V2 缺陷测试数据已处理或说明。
- [ ] Git：正常权限环境提交（含 docs/源码/交接包；不含临时产物）；给出 commit hash 与剩余边界。

---

#### 07 · 已知问题、未完成项与下一步（按优先级）

> 以下基于 2026-12-17 约 15:20 的只读诊断；接手后请先复现，再修复并更新本文件/03。

#### P0 · 阻塞完成（先做）

#### 1. case-010 种子图无效（后端演示阻塞）
- **现象**：隔离 probe 运行 case-010 返回 400：`变量引用校验失败：节点 payOrder 只能引用祖先节点的输出（当前引用了 createSubs/createUser）；节点 queryOrder ...`。
- **根因**：`backend/app/services/v3_seed.py` 的 `CASE_DEFS` 中 `case-010.aliases = ["createUser","verifyRealName","createSubs","payOrder","queryOrder"]`；`FULL_EDGES` 没有 `createSubs→payOrder` 直连，需经过 `pushCoupon`。缺中间节点导致 payOrder/queryOrder 引用非祖先。
- **修复建议**：aliases 改为 `["createUser","verifyRealName","createSubs","pushCoupon","payOrder","queryOrder"]`（或为 case-010 补显式边 `createSubs→payOrder`，推荐前者，与真实业务链路一致）；`queryOrder` 的故意错误断言保持 `$.data.status = CANCELLED`、`retry_count=0`。修复后 case-010 为 6 节点/5 边；同步更新预案/文档中的“5 节点”表述。
- **验证**：reset-demo 后确认 10 用例/8 接口/10 模块、10/3/7；运行 case-010 得到失败、`failure_analysis.overall.category=functional_bug`、`failures[0].alias=queryOrder`、`execution_logs` 非空；case-001 仍 2/2 通过。**隔离 probe 已证明：临时补图后这一结果成立（59 条日志）。**

#### 2. 前端 `vue-tsc` 8 个错误（当前草稿）
命令：`cd frontend; node node_modules/vue-tsc/bin/vue-tsc.js --noEmit`（exit 2）。精确清单：
1. `src/components/v3/V3DbWorkbench.vue(333,78)` TS2339：模板使用了 `rowJsonData`，但未在 script 暴露/定义。检查模板第 333 行附近，补 `rowJsonData` 的 computed/函数（或改成已有变量名）。
2. `src/components/v3/V3FailureReportDialog.vue(512,7)`、`(514,7)`、`(514,31)`、`(521,32)`、`(521,51)` TS18047：`bug` possibly null（`createDefectFromEvidence` 后应确保非空/提前 return）。
3. `src/components/v3/V3FailureReportDialog.vue(520,5)` TS2769：`emit("created", bug)` 时 `bug` 可能为 null，与 emit 签名 `(e:"created", bug: DefectItem)` 不匹配；在保证非空后再 emit。
4. `src/views/V3ToolboxView.vue(138,95)` TS2339：模板引用了 `onLogCaptureChange` 但未定义；补处理函数或在模板直接绑定 `store.setLogCapture`（或 `@update:model-value`）。
- 修完再跑 `vue-tsc` 直到 0；随后构建。

#### 3. 缺失自动化测试 / MCP 未测
- 新建 `backend/tests/test_v3_triage.py`：覆盖 functional_bug（2xx 断言失败/SQL 落库失败/预期失败未命中）、data_error（400/409/422）、configuration_error（变量无法解析/提取器缺值/JSON 解析失败/404/非预期 401/403/只读 SQL 拒绝）、environment_error（连接/超时/5xx）、unknown；overall 优先级与 counts；多失败节点；无失败结构；日志脱敏。
- 新建 `backend/tests/test_v3_ai_mcp.py`：manifest（7 工具/无 apply/delete/安全字段）；提案不改工作区；未知接口/环/重复别名/非法别名/节点 0/超 30/数据行>20/动态提取/未知字段；权限（viewer 不能创建；tester 能创建但不能审批；admin/owner 审批；提案人/非提案人驳回规则）；approve 仅 append 1 条、既有接口/用例深比较不变、事件/审计/before_snapshot、重复审批 409、id 冲突、接口在提案后被删则审批失败；reject/demo；列表/详情/项目隔离。
- 实测/测试 `v3_mcp_server.py`：initialize、tools/list、tools/call（只读 + create proposal）、未知方法/工具错误、token 缺失提示；确认不暴露 apply/delete。
- 现有 `test_v3_workbench.py` 4 passed；补 V2 回归 `test_v2_workspace.py`（4 passed 曾于 V3.0 验证）与安全测试 `test_security_guards.py`（如环境允许）；正常环境跑 `test_e2e_platform.py`。

#### 4. 后端安全/权限复核（`v3_ai.py` 85K，需认真读）
- probe 只验证了：demo-proposal、approve 200、重复 409、reject、未知接口 400（smoke 脚本中）、manifest 工具表、既有不变。**未验证**：viewer/tester/非 owner 权限、环/别名/超限/动态提取、审批时接口被删、before_snapshot 内容、项目隔离。
- 请逐条对照 06 安全红线检查：是否真的只 append；节点 id/edge id 是否规范化；接口引用只允许当前 workspace；是否强行静态数据、丢弃 extraction；输入大小/文本长度限制；审批人 = admin 或 project.owner；reject 权限；状态只能 pending→applied/rejected；错误信息不泄露敏感；审计字段齐全；不要出现 update/delete 既有 case/interface 的路径。
- 审查 `v3_ai.py` 体积（86K）是否包含重复/死代码；保证可维护；如重构，保留契约与测试。

#### P0/P1 · 前端联调与验证

#### 5. 构建与浏览器走查（尚未开始）
- 修完 TS 错误后：正常环境 `npm run build`（或沙箱方案见 05）；重新生成 dist；重启/刷新静态服务。
- 按 05 第 5.5 节逐项走查：请求体表单、用例库分页/树选/密度、case-001/010、执行日志/失败分析、转缺陷（V2 缺陷中心 + SVG 快照）、AI 协作页（演示提案/审批/驳回/权限/打开新用例）、公共组件（日志开关/DB 查询提取使用/适配器）、Schedules/Perf/Suites 说明条、暗色/响应式/控制台 0 报错。
- 重点排查（草稿中尚未验证的点）：
  - `V3FailureReportDialog` + `v3Evidence.ts` + `v2Workspace.ts` + `DefectsView.vue`：缺陷创建、模块映射、证据字段/快照、旧缺陷保留、`focusBugId` 定位、`v2.syncFromBackend` 时序。
  - `V3DataPanel.vue`：新执行日志 Tab 与旧数据/运行日志布局/滚动/自动展开；`latestRun` 来自 `hydrateLatestRun`（日志/分析字段在 `run` 顶层）；失败卡按钮逻辑；`V3WorkbenchView` 与之衔接。
  - `V3DbWorkbench.vue`/`V3ToolboxView.vue`：DB 查询/提取/使用是否调用 store 正确 actions；无当前用例/空 dataFields 的引导；只读错误提示；复制/下载。
  - `V3AiMcpView.vue`（150K）：列表/详情/审批/驳回字段兼容（`data.proposal` vs `data`；`data.proposals` vs 数组）；审批后 `store.load(pid,{force:true})` 再打开新用例；非管理员提示；复制命令。
  - `V3CasesView.vue`：分页与筛选 watch 循环、页码回退；`el-tree-select` 样式与父子筛选；紧凑模式可读性。
  - `V3BodyEditor` 与 InterfaceDialog/Inspector：保存/失焦/切换/恢复继承；raw/none；数字/布尔/对象类型。
  - `Schedules/Perf/Suites`：旧功能/样式；预留说明链接；无 emoji/旧文案。

#### 6. 文档与收尾
- [ ] 回填 `docs/v3/v3.1/03-implementation-notes.md`：实际实现、测试命令/结果、API 冒烟、浏览器证据、已知边界。
- [ ] 更新 `docs/v3/v3.1/04-retrospective.md`：把“草稿/待执行”改为真实 Keep/Problem/Improve；保留“先文档后执行”偏差教训。
- [ ] 更新 `docs/v3/v3.1/README.md`、`docs/v3/README.md` 状态（从“评审中/未执行”改为完成/交付）；如需可将 `02-draft-artifacts-and-cleanup.md` 归档为历史。
- [ ] 根 `README.md`：V3.1 已完成摘要 + 新入口（`/ai-mcp`、`/toolbox`、`case-010`、执行日志/转缺陷）；`CHANGELOG.md` 新增 V3.1 条目；与实现一致。
- [ ] 区分版本数字：V3.0 归档（`docs/v3/v3.0/implementation.md`、`docs/07-v3-workbench.md`）写 9 用例；V3.1 种子 10 用例（含 case-010），在文档明确说明，不要误改历史归档。
- [ ] 更新本 `handoff-v3.1/` 状态（或在交付后注明“已由 GPT 完成”）；确保 `docs/v3` 与交接包一致。
- [ ] 清理：如最终演示前跑过缺陷测试，决定保留或清空 V2 缺陷；清理 `handoff-probe/probe.db`（如不需要）；确保仓库不含临时 DB/dist/密钥/临时 Vite 配置。

#### 7. 最终演示与交付
- 重置 V3 演示数据（10/3/7）、重启后端（8000）与前端（5173 或 npm dev）、重新登录验证；若运行同一会话的静态服务需重建 dist。
- 当前演示环境/会话 job 可能失效，按 05 第 2–4 节重建；保留 `qa_lead/password123`。
- Git：正常权限环境 `git add -A; git commit; git push`（见 05 第 7 节）；确认不提交 node_modules/dist/DB/token/临时配置；给出 commit hash 与状态。
- 最终回复用户：实现了什么、怎么体验（URL/账号）、测试/验证结果、未完成/预留项、待确认问题。

#### P1/Backlog（完成主线后按时间决定）

- 真实 JMeter runner（JMX 白名单、独立进程/容器、JTL 解析、报告入库）与 PerfView 引擎选择。
- APScheduler V3 定时巡检、Webhook/IM 通知、Jenkins CI 门禁（附录 I）；V3 回归集替代旧套件。
- 真实截图/录屏适配器（Playwright）替换/补充 SVG 现场快照。
- 工作台 DB 弹窗与公共组件页合并为同一 DB 只读组件（消除两份 UI 技术债）。
- 执行日志独立表/保留期/检索归档；失败分类人工纠偏样本/LLM 辅助；自动建单开关（默认关）。
- 用例库服务端分页/索引/虚拟滚动/模块 CRUD/保存视图/批量操作/分组折叠；AI 字段级 Patch+diff/双人复核/自动回滚/LLM planner。
- V3.0 遗留：日报人员“今日/近 7 日”切换、画布缩放/小地图、接口独立调试、详情内编辑等。
- Playwright E2E 入 CI；正常环境跑通全部后端测试（含旧 E2E）与前端构建。

#### 备注：草稿中已确认可工作的部分（避免重复劳动）
- `test_v3_workbench.py` 4 passed；adapters/manifest、case-001 日志、capture_logs=false、AI demo/approve/reject、失败分类（补图后）、重复审批 409 均已在 8010 隔离 probe 验证。
- SFC 编译全部 OK；后端 Python 语法全 OK；`case-010` 只是种子图 bug，不是引擎问题。
- 请求体编辑器、用例库规模化、工具箱、AI 页面等主要代码量已写；优先级是把 8 个 TS 错误修完、构建、浏览器验证和测试补齐。

---

## 8. 附录：V3.1 评审总览与详细预案

### 8.1 V3.1 评审版总览（docs/v3/v3.1/README.md）

#### V3.1 迭代预案（评审版 · 待你确认后再执行）

> **当前状态：评审中，未进入执行。** 尚未编译、未部署、未重启服务；当前 5173/8000 运行的仍是 V3.0 演示。
> 你在上一轮要求“先写预案文档分析，再执行编译”；这份 README 是 V3.1 的**一页读懂版**。详细分析与契约见 [01-iteration-plan-analysis.md](./01-iteration-plan-analysis.md)。
> 工作区里存在此前过早启动实现而留下的**未编译代码草稿**（未提交/未部署），状态与处置见 [02-draft-artifacts-and-cleanup.md](./02-draft-artifacts-and-cleanup.md)。**是否保留、回退或继续，等你评审后决定。**

##### 1. 这一轮要解决什么

把你的 6 点想法和 V3.0 的遗留问题，整理成一套**可评审、可执行、可复盘**的 V3.1 迭代：

1. **可复盘**：把想法、需求、问题、预案、实现、复盘全部放进 `docs/v3/v3.1/`，随仓库打包 GitHub。
2. **编辑体验**：请求体从纯 JSON 文本框升级为「JSON 源码 ↔ 键值表单」可逆切换（保留原版）。
3. **AI 安全协作**：预留 AI-MCP，让 AI 协助编排，但从机制上杜绝误删/误改他人接口与编排。
4. **边界与预留**：定时巡检、JMeter、测试套件到底做/不做/预留，给出明确结论与开发者入口。
5. **用例库规模化**：保留喜欢的风格，解决用例多、模块多后的定位与浏览问题。
6. **可观测与闭环**：执行日志（真实过程+用户信息）→ 失败分类 → 证据快照 → 转缺陷；并把日志采集、数据库只读等沉淀为公共功能组件。

##### 2. 6 点想法 → 方案一页表

| 你的点 | 我的理解 | 预案方案（待评审） | 范围 |
| :--- | :--- | :--- | :--- |
| ① 记录想法/需求/问题、复盘、随 V3 打包 GitHub | 缺过程资产和决策链 | 建 `docs/v3/v3.1/`：原话记录 00、预案 01、草稿状态 02、实现记录 03（待执行后写）、复盘 04；PRD 归档；README 附打包/勿提交清单 | 本轮先完成文档（现在即可评审） |
| ② 请求体 JSON 改表单增删，保留原版+切换 | JSON 手写易错、红波浪线像报错；Headers 的键值行更好用 | 新建 `V3BodyEditor`：JSON 源码默认 +「表单键值」切换；表单可增删行；保留 number/boolean/对象/数组类型；新增字段默认字符串；非法 JSON/顶层数组不允许切表单；同时接入接口维护与节点检查器 | 计划本轮执行 |
| ③ AI-MCP 操作编排，担心误删 → 更值得提升的想法 | 不是“AI 会不会犯错”，而是“不能让 AI 有删除/直接写权限” | **Proposal-Only 提案制**：AI 只读查询 + 只能提交**新用例草案**；**无删除/修改既有接口或用例/审批工具**；管理员或项目 owner 人工审批后才**只追加 1 条新用例**；服务端校验接口引用/无环/上限/禁动态 SQL；审计+快照；MCP stdio server + 离线演示提案 + “AI 协作（MCP）”页 | 计划本轮执行（字段级 Patch/自动回滚/LLM planner 入 backlog） |
| ④ 定时巡检未完成；JMeter 预留提醒；测试套件是否冲突/能优化掉 | 边界不清，容易误以为已完成或重复建设 | 巡检/JMeter **只做预留契约 + 注册表 + 页面提醒**（reserved/P1），不假装实现；测试套件**不删除**：编排=单用例内 DAG，套件=跨用例回归集合，互补；导航改“测试套件（回归集）”，未来用 V3 用例生成回归集替代旧入口 | 计划本轮做“预留/说明”；真实调度/JMeter 仍 P1 |
| ⑤ 用例库风格喜欢；用例多、模块多怎么办 | 增长后渲染、筛选、定位会吃力 | 保留风格，只做容量增强：**可搜索模块树筛选 + 分页(12/24/48/96) + 舒适/紧凑密度 + 筛选联动**；服务端分页/索引/虚拟滚动入 backlog | 计划本轮执行 |
| ⑥ 运行日志加执行日志/用户信息/失败分类/转缺陷/公共组件 | 可观测性不足；失败到缺陷断裂；公共能力散落 | 引擎级执行日志（含 traceId/用户/环境/阶段，脱敏）+ 开始/关闭提取开关；失败分类 5 类（功能/数据/配置/环境/待研判），**只作建议、可人工改、不自动建单**；自动生成 SVG 现场快照；人工确认后写入 V2 缺陷中心；公共组件页：日志开关、数据库只读「查询/提取/使用」、证据/缺陷入口、适配器注册表；新增故意失败的 `case-010` 演示 | 计划本轮执行；真实截图/录屏入适配器预留 |

##### 3. 关键取舍与安全边界（建议重点看）

- **AI-MCP 为什么不做“AI 直接改工作区”**：直接写权限无法从机制上保证不误删；提案制把“AI 可能出错”限制为“多一个待审批草案”。AI 能做的：只读用例/接口/运行、提交新用例草案；AI 不能做的：删除、修改既有接口/用例、批准自己的提案。
- **“表单 + 原版”而非二选一**：JSON 仍是唯一存储态；表单是视图；raw/none 不变；保留类型与嵌套能力。
- **失败分类不追求“全自动判定”**：规则可解释 + 原始错误/日志/断言保留 + 人工可改分类 + **不自动建单**；数据错误默认建议修数据，功能缺陷默认建议转缺陷。
- **截图证据的现实边界**：API 运行没有天然页面截图，本轮用自动生成 **SVG 现场快照**（请求/响应/断言/日志摘要，可入缺陷）；真实浏览器截图/录屏由 `screenshot` 适配器预留。
- **公共组件的边界**：日志开关可真正复用；DB 只读在工作台与公共组件页共享 API/只读守卫，但暂保留两份 UI（记为技术债，避免一次重构风险过大）；适配器注册表让 JMeter/调度/Webhook/CI/截图有明确接入点和契约。
- **套件不删除**：保留 V2 套件可用（KEEP-01），先跑通“V3 用例 → 回归集 → 批量运行/汇总”，验证后再收敛旧入口。

##### 4. 范围分层

| 层级 | 内容 |
| :--- | :--- |
| **本轮文档（现在可评审）** | `v3.1/README`、`00` 原话与问题、`01` 预案分析、`02` 草稿状态、`04` 复盘草稿；PRD 归档；V3.0 归档 |
| **计划本轮做（确认后执行）** | 请求体双模式编辑器；AI-MCP 提案后端/审批/MCP server/页面；执行日志+失败分类+SVG 快照+缺陷弹窗+V2 缺陷联动；公共组件页+日志开关+DB 只读组件+适配器注册表；用例库规模化；case-010；Schedules/Perf/Suites 说明；测试与构建 |
| **仅预留（本轮不做真实能力）** | JMeter 执行、APScheduler 定时巡检、Webhook/IM 告警、Jenkins/CI、真实截图/录屏；均为注册表 reserved + 契约 + 页面提醒 |
| **Backlog / 下一轮** | AI 字段级 Patch+diff、双人复核、自动回滚、LLM planner；服务端分页/索引/模块 CRUD/批量操作；报告人员 7 日切换、画布缩放、接口独立调试；缺陷自动建单开关；V3 回归集替代旧套件 |
| **明确不做** | AI 直接删除/修改既有资产；数据库写操作/任意 SQL；缺陷平台双向同步；自动审批；假装完成的 JMeter/调度 |

##### 5. 想请你确认的问题（01 第 10 节同）

1. **AI 审批权限**：默认 **admin 或项目 owner**；是否要加测试经理/双人复核？
2. **功能缺陷自动建单**：默认 **人工确认、不自动建单**；是否要一个默认关闭的开关？
3. **测试套件路线**：认可“保留为回归集，未来由 V3 用例生成回归集替代旧入口”吗？还是希望更早隐藏/迁移？
4. **JMeter 后续形态**：本地独立进程 vs 容器 runner？JMX 上传与安全策略下一轮确认？
5. **失败分类**：当前“建议分类 + 人可改 + 原始证据”是否够用？是否需要后续人工纠偏样本/LLM 辅助？
6. **执行日志**：保留期/是否拆独立表/是否要检索归档？本轮计划随 run 保留。
7. **用例库**：模块搜索树 + 分页 + 密度是否满足；还需不需要保存筛选视图/批量操作/按模块分组？
8. **范围与节奏**：6 点全部本轮执行，还是先挑 1 个主线做深（如“执行日志→失败→缺陷闭环”或“AI-MCP 安全协作”）？我的建议：6 点按本预案一轮落地，但 JMeter/调度只做预留；若想更稳，可先做“日志→缺陷”主线，AI-MCP 随后。

##### 6. 评审请这样回复（省时间）

- 可以直接回复：**“按预案执行”**，或指出要改的点（例如：审批权限、自动建单、套件先隐藏、JMeter 暂不做、先做哪条主线、哪些放 backlog）。
- 也可以只批一部分：例如“先做 ②⑤⑥，③ 下一轮”。
- 对未编译草稿：默认**暂保留在工作区不部署**，确认后我继续/整理；如需**只保留文档并回退代码草稿**，说一声即可（见 [02-draft-artifacts-and-cleanup.md](./02-draft-artifacts-and-cleanup.md)）。

##### 7. 确认后的执行与验收

1. 按 [01-iteration-plan-analysis.md](./01-iteration-plan-analysis.md) 第 6 节顺序实现（共享脚手架 → 并行/主线实现 → 集成）。
2. 编译与验证：后端 pytest + API 冒烟 + `vue-tsc` + 构建 + 浏览器走查（重点：case-001 通过、case-010 失败→执行日志→转缺陷、AI 提案审批、表单类型保持、用例库分页、公共组件/DB 只读）。
3. 结果写入 [03-implementation-notes.md](./03-implementation-notes.md) 与 [04-retrospective.md](./04-retrospective.md)（替换当前草稿/占位）。
4. 准备 GitHub 打包清单；正常工作区完成 commit/push（当前沙箱内 git 索引不可写，需要你本机或授权）。

##### 8. 文档索引

| 文档 | 说明 |
| :--- | :--- |
| [00-feedback-and-ideas.md](./00-feedback-and-ideas.md) | 你的原话/截图信息、需求与问题、开放问题（append-only） |
| [01-iteration-plan-analysis.md](./01-iteration-plan-analysis.md) | 详细预案：逐项方案、安全/威胁模型、API/数据契约、文件影响地图、验收清单、风险与开放问题 |
| [02-draft-artifacts-and-cleanup.md](./02-draft-artifacts-and-cleanup.md) | 当前未编译代码草稿清单、运行状态说明、保留/回退选项 |
| [03-implementation-notes.md](./03-implementation-notes.md) | 实现记录与验证证据（**待评审确认并执行后填写**） |
| [04-retrospective.md](./04-retrospective.md) | 复盘草稿（待执行后回填）+ 本次“先文档后执行”偏差记录 |
| [../PRD-v3.0-final.md](../PRD-v3.0-final.md) | V3.0 PRD 定稿 v1.1 原文归档 |
| [../v3.0/README.md](../v3.0/README.md) | V3.0 首轮实现归档与已知边界 |

> 下一步只等你一句话：**确认执行** / **修改预案** / **先只保留文档并回退草稿**。在你确认前，我不会继续实现、编译或重启服务。

### 8.2 详细预案（docs/v3/v3.1/01-iteration-plan-analysis.md）

#### V3 迭代一预案分析：从“能跑的编排工作台”到“可复盘、可扩展、可协作的测试平台”

> 文档状态：**预案（待评审；实现已暂停，尚未进入编码/编译）**  
> 编写时间：2026-12-17（Asia/Shanghai）  
> 输入：V3.0 PRD（定稿 v1.1，见 [PRD-v3.0-final.md](../PRD-v3.0-final.md)）、V3.0 首轮实现（[V3.0 实现说明](../v3.0/implementation.md)）、用户第二轮 6 点反馈（原文见 [00-feedback-and-ideas.md](./00-feedback-and-ideas.md)）。  
> 执行顺序：**先写本预案 → 再编码/编译 → 最后补实现记录与复盘**（[03-implementation-notes.md](./03-implementation-notes.md)、[04-retrospective.md](./04-retrospective.md)）。

---

> **当前状态**：等待用户阅读评审；确认前不继续编码、不编译、不部署。预案中的“做到/完成”均为**计划**，实际验证证据待执行后回填到 03。

##### 0. 一句话结论

本轮不继续堆功能，而是补齐 V3 从“演示可用”走向“团队持续使用”的四个底座：**需求/决策/复盘可追溯；编辑体验与规模化可用性；AI-MCP 的安全协作边界；执行日志/失败研判/缺陷闭环与公共能力组件化**。同时把定时巡检、JMeter、测试套件明确为“做 / 不做 / 预留”，避免返工。

##### 1. 背景与现状

###### 1.1 V3.0 首轮已具备
接口库、自绘画布编排、DAG 执行、数据驱动/动态提取、运行证据、反向点亮、人工标记、用例库/详情、测试日报、演示靶场；旧 V2 能力保留。已知边界：附录 I P1 未接、日报人员 7 日切换未做、画布未缩放、接口库独立调试缺失、模块 CRUD UI 缺失、详情不能编辑。

###### 1.2 第二轮反馈暴露的真实问题
| 编号 | 现象/诉求 | 本质问题 |
| :--- | :--- | :--- |
| F1 | 想法/需求/问题没有集中记录，无法复盘 | 过程资产缺失，GitHub 只有结果没有决策链 |
| F2 | 请求体 JSON 手写易错，希望像 Headers 一样表单增删，保留原版切换 | 缺少结构表单与原文之间的可逆切换 |
| F3 | 想用 AI-MCP 帮忙编排，但怕误删他人接口/编排 | 缺少受控写入边界与审批机制 |
| F4 | 定时巡检未完成；JMeter 等专业工具未接；测试套件是否与编排冲突 | 能力边界未定，缺口没有显性化 |
| F5 | 用例/模块多了怎么办，保留当前风格 | 客户端全量列表与扁平筛选在增长后会卡、难定位 |
| F6 | 运行日志之外要真实执行日志/用户信息；报错判断数据/功能错误、附证据转缺陷；希望公共组件（日志提取开关、数据库组件等） | 可观测性不足 + 失败到缺陷闭环断裂 + 公共能力散落页面 |

###### 1.3 本轮验收故事
1. GitHub 仓库内可看到 PRD、想法记录、预案、实现、复盘、打包清单。
2. 请求体在接口弹窗与节点检查器中支持 **JSON 源码 ↔ 键值表单** 切换、表单增删行、类型/格式保持、原版保留。
3. AI 通过 MCP/提案创建**新用例草案** → 页面审阅风险 → 人工批准后才写入；不能删除或修改既有接口/用例；MCP server 可被外部 AI 调用。
4. 巡检/性能/套件页面明确预留状态、JMeter 契约、套件关系；不再误导为“已完整实现”。
5. 用例 100+、模块 50+ 时仍可搜索模块树、分页、紧凑浏览，风格不变。
6. 运行 case-010（故意失败演示）看到执行日志、失败分类、证据快照，一键转缺陷并在缺陷中心查看；公共组件页可独立使用日志开关与数据库查询/提取/使用。

##### 2. 范围与原则

###### 2.1 本轮做
- docs/v3 文档体系、PRD 归档、打包清单、复盘。
- 请求体表单/JSON 切换编辑器（接口维护 + 节点检查器）。
- AI-MCP 提案制协作：提案表/API、MCP stdio server、AI 协作页、演示提案、人工审批、审计。
- 执行日志 + 失败分类 + 缺陷上报：引擎日志、capture 开关、分类建议、SVG 现场快照、转 V2 缺陷中心。
- 公共组件：日志采集开关、数据库只读“查询/提取/使用”、证据/缺陷组件、组件与适配器注册表（含 JMeter/调度/Webhook/CI/截图预留）。
- 用例库规模化：模块搜索树、分页、密度切换、筛选联动。
- 预留说明：Schedules/Perf/Suites 页面说明；新增演示用例 case-010。
- 自动化测试、编译、浏览器验证、服务重启。

###### 2.2 本轮不做
- 真实 JMeter 执行、APScheduler V3 调度、Webhook 告警、Jenkins 异步门禁（仅接口契约 + 注册表 + 页面提醒）。
- 真正 LLM 接入/模型路由；本轮交付 MCP server + 提案 API + 离线演示提案，外部 AI 通过 MCP 接入。
- AI 修改/删除既有用例或接口、字段级 Patch、自动审批/自动回滚（记入 backlog）。
- 数据库写操作/任意 SQL（保持只读 SELECT/WITH）。
- 真实浏览器截图（截图适配器预留；API 运行生成 SVG 现场快照）。
- 缺陷平台双向同步；重构 V2 旧页面（仅说明与少量文案清理）。

###### 2.3 原则
可逆优先（保留原版/旧路由/旧套件）；默认安全（AI 无删除/无直接写；DB 只读；日志脱敏）；先契约后实现；公共能力组件化；保留视觉风格；不破坏 V2。

##### 3. 逐项预案

###### 3.1 文档与 GitHub 打包（F1）
- 新建 `docs/v3/v3.1/`：`README.md`（评审总览/导航/打包/MCP 配置）、`00-feedback-and-ideas.md`（用户原话、截图信息、需求/问题、开放问题，append-only）、`01-iteration-plan-analysis.md`（本预案）、`02-draft-artifacts-and-cleanup.md`（当前草稿状态与处置）、`03-implementation-notes.md`（实现+验证，待执行后写）、`04-retrospective.md`（复盘）、`../PRD-v3.0-final.md`（PRD 原文归档）、`../v3.0/`（首轮归档）。
- README/CHANGELOG 增加 V3 文档入口；打包清单列出需提交/勿提交内容（临时 DB、node_modules、密钥、构建产物）。
- 复盘模板：每轮“用户原话 → 归类 → 决策 → 实现 → 验证 → 遗留”。

###### 3.2 请求体 JSON ↔ 表单（F2）
**现状**：`V3InterfaceDialog` 与 `V3Inspector` 仅 JSON textarea，变量被高亮成红波浪线；Headers/Query 是键值行。
**方案对比**：A 全改表单（丢失嵌套/原格式，否）；**B 双模式可逆切换（采用）**；C 引入 Monaco/JSON Schema（体积大，不做）。
**设计 `V3BodyEditor.vue`**：
- Props：`modelValue: string`、`bodyType: 'json'|'form'|'raw'|'none'`、`placeholder/rows`；事件：`update:modelValue`、`blur`。
- 仅 `json/form` 显示切换段：`表单键值 / JSON 源码`；默认保留 `JSON 源码`，一键切换。
- 表单：每行 key/value/删除 + 添加字段；空态。
- 转换规则：
  - JSON→行：仅顶层对象；记录每字段原类型（string/number/boolean/null/object/array）；对象/数组值以紧凑 JSON 文本编辑；顶层数组/标量不转表单并提示用 JSON 模式。
  - 行→JSON：保留原类型；原 number/boolean/null 合法则维持；原对象/数组合法 JSON 则解析，否则按字符串；**新增字段默认字符串**（防止手机号变数字），值以 `{` / `[` 开头时按 JSON 解析；空键忽略；重复键后者覆盖并提示；空值保留空串。
  - JSON→表单失败不切换、toast、保留源码；表单→JSON 始终合法。
- 集成：接口弹窗替换 textarea（保存仍走 `parseBodyText` 校验）；检查器替换 `bodyDraft`（表单实时回写，`@blur` 触发 `applyBody`）；raw/none 不变；变量原文不替换。
**验收**：模板/现有接口打开一致；表单增删切回类型语义正确；quantity=1 仍为 number；非法 JSON 阻止；节点覆盖/恢复继承正常；tsc/构建通过。

###### 3.3 AI-MCP 安全协作（F3）
**威胁与对策**
| 风险 | 对策 |
| :--- | :--- |
| 误删/覆盖既有资产 | v1 无删除/无编辑既有资产工具；只允许提交新用例草案；应用时仅追加 1 条新用例 |
| 越权/跨项目 | 复用 JWT+项目隔离；写入需 editor+；审批仅 admin 或项目 owner |
| 错误/恶意 payload | 服务端校验：接口存在、节点 1–30、别名唯一合法、边有效、无环、数据行 ≤20、禁止动态提取（防 SQL 注入）、未知字段丢弃 |
| 误点批准/并发 | 展示节点/连线/数据/风险与“仅追加”声明；二次确认；应用前重校验接口仍存在；重新读取最新工作区再追加 |
| 审计缺失 | 记录提案人、需求、风险、审批人、时间、applied_case_id、before_snapshot |
| 提示注入 | AI 无审批/无删除；安全规则在 manifest + 服务端强制，不依赖提示词 |

**架构（Proposal-Only）**
```mermaid
flowchart LR
  U[用户对 AI 说需求] --> AI[外部 AI / MCP Client]
  AI -->|只读工具| API[(V3 API)]
  AI -->|v3_create_case_proposal| P[(v3_ai_proposals pending)]
  API -->|只读| W[(v3_workspaces)]
  P --> UI[AI 协作 MCP 页 人工审阅]
  UI -->|驳回| R[rejected]
  UI -->|批准并应用 admin/owner| A[服务端重校验 + 仅追加新用例]
  A --> W
  A --> AUDIT[(审计: 提案人/审批人/时间/caseId)]
  AI -.->|无删除/无直接写/无审批工具| X[拒绝]
```

**MCP 工具**：只读 `v3_get_workspace_summary / v3_list_interfaces / v3_list_cases / v3_get_case`；提案 `v3_create_case_proposal / v3_list_proposals / v3_get_proposal`；**无 apply/approve/reject/delete/update 既有资产**。审批只在 UI 或管理员 API。协议 MCP stdio JSON-RPC 2.0（initialize/tools/list/tools/call），脚本 `backend/scripts/v3_mcp_server.py`，环境变量 `QA_API_BASE / QA_TOKEN / QA_PROJECT_ID`。

**数据**：新表 `v3_ai_proposals`（id, project_id, title, requirement, status, source, base_case_id, proposed_case, risk_notes, validation, created_by/name, reviewed_by/name/at, applied_case_id, before_snapshot, created_at）。`proposed_case` 仅接受安全字段，服务端生成新 id `case-ai-xxxx`、状态 not_started、清 last_run/needs_retest、强制静态数据、created_by=提案人。

**API（新 `v3_ai.py`）**：`GET manifest`；`POST/GET proposals`；`GET proposals/{id}`；`POST proposals/{id}/approve`（admin/owner）；`POST .../reject`（admin/owner/提案人）；`POST demo-proposal`（editor+，基于 base case 副本，离线演示非大模型）。
**应用**：重校验接口存在 → 新 id 冲突则重生成 → append case + 写 `v3_case_events(source=ai)` → 更新提案/审计 → 不动既有 case/interface。
**未来**：字段级 Patch+diff、双人复核、AI Token scope、自动回滚、LLM planner。

###### 3.4 定时巡检、JMeter、测试套件（F4）
- **定时巡检**：现状 V2 巡检可用；V3 编排未接 APScheduler（PRD 附录 I 为 P1）。本轮不接真实调度；加“V3 编排定时巡检（P1 预留）”说明卡与契约（选择 V3 用例、scope、Cron、失败重跑、Webhook、回写开关；未来 `v3_schedule_tasks` + 调用现有 run 引擎、回写关闭不改状态/日报、统一通知事件）。旧 V2 巡检保留可用。
- **JMeter**：现状内置异步压测引擎 + Locust 导出；不接 JMeter。本轮加适配器注册表条目 + PerfView 说明条：状态 reserved、输入契约（jmx_path/target_url/threads/ramp_up/duration/env_vars）、输出契约（samples/error_rate/p95/p99/rps/jtl/report/logs）、扩展点（后端 `V3PerfEngineAdapter`、独立 runner、JMX 白名单/SSRF、JTL 解析），不引入 Java/JMeter 依赖。未来：适配器协议 + 任务队列 + 报告入库。
- **测试套件**：编排=单用例内部接口 DAG；套件=跨用例回归集合/调度。不直接冲突，但 V3 若再造“套件”会重叠。**结论：不删除**（PRD KEEP-01；V2 回归依赖）；定位为“回归集”，导航改“测试套件（回归集）”，页面加关系说明；未来 V3.1 支持引用 V3 用例生成回归集并批量运行/汇总，替代旧 Pytest 套件入口。验收：说明清晰、页面/接口可用、文档给收敛路线。

###### 3.5 用例库规模化（F5）
**方案（保留风格）**
1. 分页：默认 12/页，可选 12/24/48/96；筛选/排序/切项目回第 1 页；越界自动收敛；底部 `el-pagination`（total/sizes/prev/pager/next/jumper）。仍客户端分页；1000+ 再做服务端分页/虚拟滚动（backlog）。
2. 模块搜索树：`el-tree-select`（filterable、check-strictly、展开一级、显示节点用例数），保留父含子语义；搜索模块名/路径；清除；已选提示。
3. 密度切换：舒适/紧凑；紧凑隐藏描述与次要标签、减小内边距；沿用 `--qa-*` 与卡片样式。
4. 筛选/空态：保留状态/优先级/关键词/排序；分页后空页回退；筛选无结果原空态；移动端分页换行。
5. Backlog：服务端分页/搜索索引、模块 CRUD、批量操作、保存视图、分组折叠、虚拟滚动。
**验收**：9 条视觉不劣化；临时扩充 ≥120 条/≥40 模块验证；筛选/分页/树选/紧凑正确；现有操作不回归。

###### 3.6 执行日志、失败分析、缺陷与公共组件（F6）

#### 3.6.1 执行日志
- 引擎按阶段采集：run 开始/结束、行开始/结束、节点开始、延时、尝试开始、HTTP 请求发出（方法/URL/脱敏 headers/body 摘要）、响应（状态/耗时/脱敏摘要）、提取器、断言逐条、SQL（SQL 摘要/行数/通过）、重试原因、错误摘要、完成。
- 字段：`ts, offset_ms, level, phase, node_id?, alias?, attempt?, message, detail?`；run 级额外 `run_meta={trace_id, actor_id, actor_name, trigger, env_name, base_url, mode, started_at, capture_logs}`；trace_id 由 API 生成（`v3-...`）。
- 脱敏：复用现有 mask；不记录原始 Token/密码/Cookie；错误仅摘要，不露本地路径/凭据。
- 存储：不新增表列；写入 `V3Run.summary.execution_logs / failure_analysis / run_meta`；`_serialize_run` 提升为顶层字段；旧 run 兼容为空。
- 开关：`capture_logs` 默认 true；`V3LogCaptureSwitch` 控制 `store.logCaptureEnabled`（localStorage 持久化）并随运行传入；关闭后 `execution_logs=[]`、`run_meta.capture_logs=false`，UI 提示本次未提取。
- UI：底部第三 Tab “执行日志”；traceId/用户/环境/耗时/进度；级别/节点/关键字筛选；复制/下载；空态引导开始提取；失败时自动展开或显眼提示。与“运行日志”（结果导向）互补。

#### 3.6.2 失败分类
- 输出 `failure_analysis = {overall, failures, counts}`；每失败节点：`node_id, alias, op_name, category, category_label, title, reason, confidence, http_status, error, suggestions[], log_excerpts[], can_retry`。
- 规则（确定性、可解释、可测试）：
  | 分类 | 标签 | 典型信号 | 建议 |
  | :--- | :--- | :--- | :--- |
  | functional_bug | 疑似功能缺陷 | HTTP 2xx 但断言（JSONPath/文本/耗时/SQL 落库）失败；预期失败节点未按预期失败 | 转缺陷并通知开发，附证据 |
  | data_error | 疑似数据错误 | HTTP 400/409/422（重复手机号/参数缺失/非法状态）| 修正数据后重跑 |
  | configuration_error | 疑似配置/参数错误 | 变量无法解析、提取器缺值、JSON/请求体解析失败、404/路径、401/403 非预期、SQL 被只读守卫拒绝 | 检查参数/变量/鉴权/映射 |
  | environment_error | 疑似环境/服务异常 | 连接失败/超时/DNS；HTTP 5xx | 检查环境/网络/服务后重试 |
  | expected_failure_mismatch | 预期失败未命中 | expected_failure 节点断言失败且实际 2xx（可作为 functional_bug 子标签） | 核对预期失败断言/业务规则 |
  | unknown | 待人工研判 | 其他 | 查看原始错误/日志人工判断 |
- 优先级：配置/前置错误 > 环境/网络 > 认证/路径 > 数据类 4xx > 断言/业务失败（功能）> unknown；整体取最高优先并汇总 counts；节点保留各自分类。
- **辅助建议而非黑盒**：缺陷弹窗允许人工改分类/严重级；证据保留原始 error/HTTP/断言；不自动建缺陷。

#### 3.6.3 缺陷上报
- 复用 V2 缺陷中心（/defects）与 `createDefectFromEvidence`；扩展 `EvidenceSnapshot` 可选字段：source='v3'、v3RunId/CaseId/NodeAlias、failureCategory/Reason、logs、screenshots[]、runMeta/userInfo。
- V3 模块→V2 缺陷模块映射：按 V3 根模块创建/复用 V2 模块并设置默认开发责任人；避免编号落到 GEN；标题/严重级/分类/描述预填可改；复现步骤含 traceId/环境/用户/节点/请求/日志摘要；SQL 证据映射。
- **截图证据**：API 运行自动生成“运行现场证据快照”SVG（请求/响应/断言/日志摘要），data URL 存入 screenshots；缺陷详情可预览；未来真实截图/录屏由 `screenshot` 适配器接入。
- 交互：执行日志失败分析卡 → “转缺陷” → `V3FailureReportDialog`（预填/分类/严重级/证据摘要/快照预览）→ 提交 → 写入 v2 缺陷并 `persist` → 跳转 `/defects?focusBugId=...` 或提示；数据错误主按钮“修正数据并重跑”、次按钮“仍转缺陷”；功能缺陷主按钮“转缺陷并通知开发”。
- `DefectsView.vue` 证据抽屉增加 V3 日志摘要与截图展示（若存在）；其他流程不变。
- 写入前确保 v2 已 sync（MainLayout 已做），追加不改旧缺陷；写后持久化；测试核对旧缺陷数量不丢。

#### 3.6.4 公共组件页与注册表
- 新页 `/toolbox`（公共组件）+ 新导航入口；后端 `GET /projects/{pid}/v3/adapters` 注册表（components + adapters）。
- 本轮落地组件：
  1. `V3LogCaptureSwitch.vue`：开始提取日志/关闭提取日志；嵌入执行日志 Tab 与公共组件页。
  2. 数据库只读组件（公共组件页）：查询（只读 SQL + 结果表）/ 提取（列映射 → 数据行）/ 使用（复制 JSON/CSV/SQL、写入当前用例静态数据、设为当前用例动态提取、复制为 SQL 断言）；复用 `/v3/db/preview` 只读守卫。工作台原 DB 弹窗保留（同一 API/规则；后续可抽同一组件）。
  3. 失败证据/缺陷组件：嵌在工作台执行日志 Tab；公共组件页说明与入口；`V3FailureReportDialog` 可复用。
  4. 适配器注册表：ready 组件（log_capture / db_readonly / evidence_defect / ai_mcp）与 reserved 适配器（jmeter / scheduler / webhook / jenkins / screenshot），带契约、状态、扩展点；Schedules/Perf/Suites 说明条链接至此。
  5. 扩展想法（记录）：数据生成组件（动态函数注册表）、环境/变量/密钥管理、断言模板库、Mock/桩、通知组件、截图/录屏、测试数据清理、AI 工具网关（鉴权/配额/审计）。
- 组件化原则：单一职责、props/emits 清晰、不耦合路由、状态可持久化、无隐式提权、契约文档化。

#### 3.6.5 演示用例 case-010
- 新增 `case-010`「失败研判演示：支付后订单状态断言不符」：注册→实名→订阅→支付→回查（5 节点）；queryOrder 断言故意写 `$.data.status = CANCELLED`（实际 PAID）→ HTTP 200 但断言失败 → functional_bug；初始 not_started；不改变既有 9 条行为。报表初始：应测 10、已完成 3、未完成 7；同步测试/文档。数据错误演示：将数据改为已注册手机号 → 409 → data_error。

##### 4. 数据模型与 API 变更
- 新表 `v3_ai_proposals`（自动 create_all，旧库无需迁移）；`v3_runs` 结构不变（日志/分析/run_meta 在 summary JSON，`_serialize_run` 提升顶层）。
- `POST /v3/cases/{cid}/run` 请求加 `capture_logs: bool = true`；run 响应加 `execution_logs[] / failure_analysis / run_meta`；GET run 同样返回。
- 新增 `/v3/ai-mcp/*`、`GET /projects/{pid}/v3/adapters`；其余不变。
- 权限：JWT+项目隔离；AI 提案写 editor+；审批 admin 或项目 owner；adapters/manifest 登录可读。
- 前端路由：新增 `/ai-mcp`、`/toolbox`；导航“自动化测试”加“AI 协作（MCP）”“公共组件”；“测试套件”→“测试套件（回归集）”。

##### 5. 文件影响地图
| 模块 | 文件 | 负责人 |
| :--- | :--- | :--- |
| 文档 | docs/v3/**、docs/07、README、CHANGELOG | 主 Agent |
| 请求体编辑器 | V3BodyEditor.vue（新）、V3InterfaceDialog.vue、V3Inspector.vue | 子任务 A |
| 用例库规模化 | V3CasesView.vue | 子任务 B |
| 执行日志后端 | v3_exec.py、v3_triage.py（新）、v3.py、test_v3_triage.py | 子任务 C |
| 日志/缺陷 UI | V3DataPanel.vue、V3FailureReportDialog.vue（新）、v2Workspace.ts、DefectsView.vue | 子任务 D |
| 公共组件/适配器 | V3ToolboxView.vue（新）、V3LogCaptureSwitch.vue（新）、v3_adapters.py、v3_public.py、Schedules/Perf/Suites 说明条 | 子任务 G + 主 Agent |
| AI-MCP | entities.py（表）、v3_ai.py（新）、v3_mcp_server.py（新）、test_v3_ai_mcp.py、V3AiMcpView.vue（新） | 子任务 E/F + 主 Agent 共享 |
| 共享管线 | api/client.ts、stores/v3Workspace.ts、router、MainLayout、main.py、v3_seed.py（case-010） | 主 Agent |

##### 6. 实施顺序
1. P0 文档冻结（README/00/01、PRD/02 归档）。
2. 共享脚手架：提案表、适配器、client/store、路由/导航、V3LogCaptureSwitch、API 契约。
3. 并行编码（A–G），主 Agent 做共享、适配器、case-010、文档收尾、集成。
4. 编译/测试/浏览器走查/重启。
5. 实现记录、复盘、README/CHANGELOG、打包清单、提交尝试。

##### 7. 测试与验收清单
###### 7.1 后端
- [ ] 更新 V3 工作区测试（10 条 / 初始 3 完成 7 未完成）；V2 workspace 回归。
- [ ] 失败分类单测覆盖 5 类 + unknown。
- [ ] 日志：运行 case-010 产生 run/row/node/attempt 日志；含 trace_id/actor/env；脱敏；capture_logs=false 无日志；旧 run 兼容。
- [ ] AI-MCP：manifest；提案不改变工作区；非法 payload 拒绝；批准仅追加 1 条；重复批准 409；权限 403；驳回不改；demo 正常；MCP server initialize/tools/list/tools/call。
- [ ] adapters 注册表含 JMeter 契约；只读 SQL 回归。
- [ ] case-010 真跑 → functional_bug + 日志非空；case-001 仍通过；reset 恢复 10 条。
###### 7.2 前端
- [ ] tsc 0 错误、构建成功、控制台 0 报错。
- [ ] 请求体双模式/类型/嵌套/非法/节点应用/恢复继承。
- [ ] 用例库分页/树选/紧凑/回页/空态/120+ 数据性能。
- [ ] 执行日志 Tab：筛选、复制、下载、开关、失败分析、转缺陷。
- [ ] 缺陷弹窗/证据快照/缺陷中心展示/定位；数据错误与功能缺陷路径。
- [ ] 公共组件页：日志开关、DB 查询/提取/使用、适配器契约、跳转；巡检/性能/套件说明。
- [ ] AI 协作页：规则、工具、演示提案、审批/驳回、新用例打开、权限。
- [ ] 暗色快速检查。
###### 7.3 发布
- [ ] docs/v3 全套、README/CHANGELOG、打包清单；演示账号；干净初始态；服务运行；不提交临时 DB/密钥/构建产物。

##### 8. 风险与回滚
| 风险 | 缓解 | 回滚 |
| :--- | :--- | :--- |
| 共享文件冲突 | 共享文件主 Agent 改；子任务独立文件；先契约 | 分支未推送，可回退 |
| 引擎日志破坏运行 | 日志失败不影响执行；可选参数；case-001/007 回归 | 回退 v3_exec/v3.py |
| 日志泄密 | 复用 mask；摘要；测试断言无明文 token | 关闭 capture / 清除日志 |
| 分类误判 | 规则可解释 + 证据 + 人工改；不自动建单 | 调整规则/展示原始错误 |
| AI 误批准/恶意 | 仅追加新用例、无删除、重校验、权限、二次确认、快照、审计 | 删除新用例/恢复快照 |
| 缺陷写入覆盖 V2 | 追加不改旧；persist；测试核对旧缺陷数 | 手动删除新增缺陷 |
| 用例库回归 | 保留筛选逻辑，分页仅 slice；浏览器验证 | 回退 V3CasesView |
| 沙箱构建/临时 DB | 沙箱安全 Vite 配置、临时 DB、重启文档 | 重建 DB/dist |
| 范围膨胀 | 预留项只做注册表+提醒+文档 | 裁剪计划外 |

##### 9. Backlog
服务端分页/索引、模块 CRUD、批量操作/保存视图/虚拟滚动；AI 字段级 Patch/diff/双人复核/自动回滚/LLM planner；真实 JMeter/Locust 适配；APScheduler/Webhook/CI；真实截图/录屏；日志检索/归档/脱敏配置；DB 模板/断言生成/Mock；测试套件迁移为 V3 回归集。

##### 10. 开放问题
1. AI 审批权限：当前 admin 或项目 owner；是否需要指定测试经理/双人复核？
2. 失败分类是否允许人工纠偏回写（后续规则/LLM 调优）？
3. 功能缺陷自动建单开关是否需要？本轮人工确认。
4. 测试套件最终形态（迁回回归集 vs 保留 V2 并 V3.1 平行新增）？
5. JMeter 形态：本地进程 vs 容器 runner？JMX 安全策略？
6. 执行日志保留时长/是否独立表？
7. 用例库下一阶段是否需要分组折叠/保存视图/批量操作？
8. GitHub 公开范围与截图脱敏规范？

##### 11. 需求追踪矩阵
| 点 | 摘要 | 落地 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 记录/复盘/随 V3 打包 GitHub | docs/v3 全套 + 打包清单 | 完成 |
| 2 | 请求体表单增删 + 原版切换 | V3BodyEditor + 接口弹窗/检查器 | 完成 |
| 3 | AI-MCP 安全操作编排 | 提案表/API/审批/MCP server/UI/演示；仅追加新用例、无删除 | 计划完成（待评审；字段级/自动回滚见 backlog） |
| 4 | 定时巡检、JMeter 预留、套件是否冲突 | 适配器注册表 + 三页面说明 + 套件关系分析（保留为回归集） | 计划预留/分析（待评审）；真实调度/JMeter 仍 P1 |
| 5 | 用例库规模化且保留风格 | 模块搜索树 + 分页 + 密度 + 联动 | 计划完成（待评审；服务端分页后续） |
| 6 | 执行日志/失败分类/缺陷证据/公共组件 | 引擎日志 + 分类 + 缺陷弹窗 + SVG 快照 + V2 缺陷联动 + 公共组件页 | 计划完成（待评审；真实截图/JMeter 等适配器预留） |

> 下一步：按第 6 节执行编码；完成后补 [03-implementation-notes.md](./03-implementation-notes.md) 与 [04-retrospective.md](./04-retrospective.md)。

---

## 9. 交接包文件清单

- `START-HERE.md`、`01`–`07`、本文件 `HANDOFF-V3.1-ALL-IN-ONE.md`
- `reference/docs-v3/**`（V3.1 评审包 + V3.0 归档 + PRD）、`reference/docs-07-v3-workbench.md`
- `tools/`（smoke_v31.py、probe_continue.py、serve_v3.mjs、vite.v3.config.mjs、README）
- `diagnostics/`（vue-tsc 错误、后端测试摘要、probe 摘要）

> 结束。接手后请先修 `case-010` 种子依赖与 8 个 TS 错误，再按 `07` 的优先级推进，最后回填 `docs/v3/v3.1/03`、`04` 与根 README/CHANGELOG，并重启/重置演示环境。
