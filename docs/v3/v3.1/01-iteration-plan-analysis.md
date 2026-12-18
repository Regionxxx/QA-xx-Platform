# V3 迭代一预案分析：从“能跑的编排工作台”到“可复盘、可扩展、可协作的测试平台”

> 文档状态：**预案（待评审；实现已暂停，尚未进入编码/编译）**  
> 编写时间：2026-12-17（Asia/Shanghai）  
> 输入：V3.0 PRD（定稿 v1.1，见 [PRD-v3.0-final.md](../PRD-v3.0-final.md)）、V3.0 首轮实现（[V3.0 实现说明](../v3.0/implementation.md)）、用户第二轮 6 点反馈（原文见 [00-feedback-and-ideas.md](./00-feedback-and-ideas.md)）。  
> 执行顺序：**先写本预案 → 再编码/编译 → 最后补实现记录与复盘**（[03-implementation-notes.md](./03-implementation-notes.md)、[04-retrospective.md](./04-retrospective.md)）。

---

> **当前状态**：等待用户阅读评审；确认前不继续编码、不编译、不部署。预案中的“做到/完成”均为**计划**，实际验证证据待执行后回填到 03。

## 0. 一句话结论

本轮不继续堆功能，而是补齐 V3 从“演示可用”走向“团队持续使用”的四个底座：**需求/决策/复盘可追溯；编辑体验与规模化可用性；AI-MCP 的安全协作边界；执行日志/失败研判/缺陷闭环与公共能力组件化**。同时把定时巡检、JMeter、测试套件明确为“做 / 不做 / 预留”，避免返工。

## 1. 背景与现状

### 1.1 V3.0 首轮已具备
接口库、自绘画布编排、DAG 执行、数据驱动/动态提取、运行证据、反向点亮、人工标记、用例库/详情、测试日报、演示靶场；旧 V2 能力保留。已知边界：附录 I P1 未接、日报人员 7 日切换未做、画布未缩放、接口库独立调试缺失、模块 CRUD UI 缺失、详情不能编辑。

### 1.2 第二轮反馈暴露的真实问题
| 编号 | 现象/诉求 | 本质问题 |
| :--- | :--- | :--- |
| F1 | 想法/需求/问题没有集中记录，无法复盘 | 过程资产缺失，GitHub 只有结果没有决策链 |
| F2 | 请求体 JSON 手写易错，希望像 Headers 一样表单增删，保留原版切换 | 缺少结构表单与原文之间的可逆切换 |
| F3 | 想用 AI-MCP 帮忙编排，但怕误删他人接口/编排 | 缺少受控写入边界与审批机制 |
| F4 | 定时巡检未完成；JMeter 等专业工具未接；测试套件是否与编排冲突 | 能力边界未定，缺口没有显性化 |
| F5 | 用例/模块多了怎么办，保留当前风格 | 客户端全量列表与扁平筛选在增长后会卡、难定位 |
| F6 | 运行日志之外要真实执行日志/用户信息；报错判断数据/功能错误、附证据转缺陷；希望公共组件（日志提取开关、数据库组件等） | 可观测性不足 + 失败到缺陷闭环断裂 + 公共能力散落页面 |

### 1.3 本轮验收故事
1. GitHub 仓库内可看到 PRD、想法记录、预案、实现、复盘、打包清单。
2. 请求体在接口弹窗与节点检查器中支持 **JSON 源码 ↔ 键值表单** 切换、表单增删行、类型/格式保持、原版保留。
3. AI 通过 MCP/提案创建**新用例草案** → 页面审阅风险 → 人工批准后才写入；不能删除或修改既有接口/用例；MCP server 可被外部 AI 调用。
4. 巡检/性能/套件页面明确预留状态、JMeter 契约、套件关系；不再误导为“已完整实现”。
5. 用例 100+、模块 50+ 时仍可搜索模块树、分页、紧凑浏览，风格不变。
6. 运行 case-010（故意失败演示）看到执行日志、失败分类、证据快照，一键转缺陷并在缺陷中心查看；公共组件页可独立使用日志开关与数据库查询/提取/使用。

## 2. 范围与原则

### 2.1 本轮做
- docs/v3 文档体系、PRD 归档、打包清单、复盘。
- 请求体表单/JSON 切换编辑器（接口维护 + 节点检查器）。
- AI-MCP 提案制协作：提案表/API、MCP stdio server、AI 协作页、演示提案、人工审批、审计。
- 执行日志 + 失败分类 + 缺陷上报：引擎日志、capture 开关、分类建议、SVG 现场快照、转 V2 缺陷中心。
- 公共组件：日志采集开关、数据库只读“查询/提取/使用”、证据/缺陷组件、组件与适配器注册表（含 JMeter/调度/Webhook/CI/截图预留）。
- 用例库规模化：模块搜索树、分页、密度切换、筛选联动。
- 预留说明：Schedules/Perf/Suites 页面说明；新增演示用例 case-010。
- 自动化测试、编译、浏览器验证、服务重启。

### 2.2 本轮不做
- 真实 JMeter 执行、APScheduler V3 调度、Webhook 告警、Jenkins 异步门禁（仅接口契约 + 注册表 + 页面提醒）。
- 真正 LLM 接入/模型路由；本轮交付 MCP server + 提案 API + 离线演示提案，外部 AI 通过 MCP 接入。
- AI 修改/删除既有用例或接口、字段级 Patch、自动审批/自动回滚（记入 backlog）。
- 数据库写操作/任意 SQL（保持只读 SELECT/WITH）。
- 真实浏览器截图（截图适配器预留；API 运行生成 SVG 现场快照）。
- 缺陷平台双向同步；重构 V2 旧页面（仅说明与少量文案清理）。

### 2.3 原则
可逆优先（保留原版/旧路由/旧套件）；默认安全（AI 无删除/无直接写；DB 只读；日志脱敏）；先契约后实现；公共能力组件化；保留视觉风格；不破坏 V2。

## 3. 逐项预案

### 3.1 文档与 GitHub 打包（F1）
- 新建 `docs/v3/v3.1/`：`README.md`（评审总览/导航/打包/MCP 配置）、`00-feedback-and-ideas.md`（用户原话、截图信息、需求/问题、开放问题，append-only）、`01-iteration-plan-analysis.md`（本预案）、`02-draft-artifacts-and-cleanup.md`（当前草稿状态与处置）、`03-implementation-notes.md`（实现+验证，待执行后写）、`04-retrospective.md`（复盘）、`../PRD-v3.0-final.md`（PRD 原文归档）、`../v3.0/`（首轮归档）。
- README/CHANGELOG 增加 V3 文档入口；打包清单列出需提交/勿提交内容（临时 DB、node_modules、密钥、构建产物）。
- 复盘模板：每轮“用户原话 → 归类 → 决策 → 实现 → 验证 → 遗留”。

### 3.2 请求体 JSON ↔ 表单（F2）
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

### 3.3 AI-MCP 安全协作（F3）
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

### 3.4 定时巡检、JMeter、测试套件（F4）
- **定时巡检**：现状 V2 巡检可用；V3 编排未接 APScheduler（PRD 附录 I 为 P1）。本轮不接真实调度；加“V3 编排定时巡检（P1 预留）”说明卡与契约（选择 V3 用例、scope、Cron、失败重跑、Webhook、回写开关；未来 `v3_schedule_tasks` + 调用现有 run 引擎、回写关闭不改状态/日报、统一通知事件）。旧 V2 巡检保留可用。
- **JMeter**：现状内置异步压测引擎 + Locust 导出；不接 JMeter。本轮加适配器注册表条目 + PerfView 说明条：状态 reserved、输入契约（jmx_path/target_url/threads/ramp_up/duration/env_vars）、输出契约（samples/error_rate/p95/p99/rps/jtl/report/logs）、扩展点（后端 `V3PerfEngineAdapter`、独立 runner、JMX 白名单/SSRF、JTL 解析），不引入 Java/JMeter 依赖。未来：适配器协议 + 任务队列 + 报告入库。
- **测试套件**：编排=单用例内部接口 DAG；套件=跨用例回归集合/调度。不直接冲突，但 V3 若再造“套件”会重叠。**结论：不删除**（PRD KEEP-01；V2 回归依赖）；定位为“回归集”，导航改“测试套件（回归集）”，页面加关系说明；未来 V3.1 支持引用 V3 用例生成回归集并批量运行/汇总，替代旧 Pytest 套件入口。验收：说明清晰、页面/接口可用、文档给收敛路线。

### 3.5 用例库规模化（F5）
**方案（保留风格）**
1. 分页：默认 12/页，可选 12/24/48/96；筛选/排序/切项目回第 1 页；越界自动收敛；底部 `el-pagination`（total/sizes/prev/pager/next/jumper）。仍客户端分页；1000+ 再做服务端分页/虚拟滚动（backlog）。
2. 模块搜索树：`el-tree-select`（filterable、check-strictly、展开一级、显示节点用例数），保留父含子语义；搜索模块名/路径；清除；已选提示。
3. 密度切换：舒适/紧凑；紧凑隐藏描述与次要标签、减小内边距；沿用 `--qa-*` 与卡片样式。
4. 筛选/空态：保留状态/优先级/关键词/排序；分页后空页回退；筛选无结果原空态；移动端分页换行。
5. Backlog：服务端分页/搜索索引、模块 CRUD、批量操作、保存视图、分组折叠、虚拟滚动。
**验收**：9 条视觉不劣化；临时扩充 ≥120 条/≥40 模块验证；筛选/分页/树选/紧凑正确；现有操作不回归。

### 3.6 执行日志、失败分析、缺陷与公共组件（F6）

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
- 新增 `case-010`「失败研判演示：支付后订单状态断言不符」：注册→实名→订阅→发券→支付→回查（6 节点，实施时补齐发券依赖）；queryOrder 断言故意写 `$.data.status = CANCELLED`（实际 PAID）→ HTTP 200 但断言失败 → functional_bug；初始 not_started；不改变既有 9 条行为。报表初始：应测 10、已完成 3、未完成 7；同步测试/文档。数据错误演示：将数据改为已注册手机号 → 409 → data_error。

## 4. 数据模型与 API 变更
- 新表 `v3_ai_proposals`（自动 create_all，旧库无需迁移）；`v3_runs` 结构不变（日志/分析/run_meta 在 summary JSON，`_serialize_run` 提升顶层）。
- `POST /v3/cases/{cid}/run` 请求加 `capture_logs: bool = true`；run 响应加 `execution_logs[] / failure_analysis / run_meta`；GET run 同样返回。
- 新增 `/v3/ai-mcp/*`、`GET /projects/{pid}/v3/adapters`；其余不变。
- 权限：JWT+项目隔离；AI 提案写 editor+；审批 admin 或项目 owner；adapters/manifest 登录可读。
- 前端路由：新增 `/ai-mcp`、`/toolbox`；导航“自动化测试”加“AI 协作（MCP）”“公共组件”；“测试套件”→“测试套件（回归集）”。

## 5. 文件影响地图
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

## 6. 实施顺序
1. P0 文档冻结（README/00/01、PRD/02 归档）。
2. 共享脚手架：提案表、适配器、client/store、路由/导航、V3LogCaptureSwitch、API 契约。
3. 并行编码（A–G），主 Agent 做共享、适配器、case-010、文档收尾、集成。
4. 编译/测试/浏览器走查/重启。
5. 实现记录、复盘、README/CHANGELOG、打包清单、提交尝试。

## 7. 测试与验收清单
### 7.1 后端
- [ ] 更新 V3 工作区测试（10 条 / 初始 3 完成 7 未完成）；V2 workspace 回归。
- [ ] 失败分类单测覆盖 5 类 + unknown。
- [ ] 日志：运行 case-010 产生 run/row/node/attempt 日志；含 trace_id/actor/env；脱敏；capture_logs=false 无日志；旧 run 兼容。
- [ ] AI-MCP：manifest；提案不改变工作区；非法 payload 拒绝；批准仅追加 1 条；重复批准 409；权限 403；驳回不改；demo 正常；MCP server initialize/tools/list/tools/call。
- [ ] adapters 注册表含 JMeter 契约；只读 SQL 回归。
- [ ] case-010 真跑 → functional_bug + 日志非空；case-001 仍通过；reset 恢复 10 条。
### 7.2 前端
- [ ] tsc 0 错误、构建成功、控制台 0 报错。
- [ ] 请求体双模式/类型/嵌套/非法/节点应用/恢复继承。
- [ ] 用例库分页/树选/紧凑/回页/空态/120+ 数据性能。
- [ ] 执行日志 Tab：筛选、复制、下载、开关、失败分析、转缺陷。
- [ ] 缺陷弹窗/证据快照/缺陷中心展示/定位；数据错误与功能缺陷路径。
- [ ] 公共组件页：日志开关、DB 查询/提取/使用、适配器契约、跳转；巡检/性能/套件说明。
- [ ] AI 协作页：规则、工具、演示提案、审批/驳回、新用例打开、权限。
- [ ] 暗色快速检查。
### 7.3 发布
- [ ] docs/v3 全套、README/CHANGELOG、打包清单；演示账号；干净初始态；服务运行；不提交临时 DB/密钥/构建产物。

## 8. 风险与回滚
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

## 9. Backlog
服务端分页/索引、模块 CRUD、批量操作/保存视图/虚拟滚动；AI 字段级 Patch/diff/双人复核/自动回滚/LLM planner；真实 JMeter/Locust 适配；APScheduler/Webhook/CI；真实截图/录屏；日志检索/归档/脱敏配置；DB 模板/断言生成/Mock；测试套件迁移为 V3 回归集。

## 10. 开放问题
1. AI 审批权限：当前 admin 或项目 owner；是否需要指定测试经理/双人复核？
2. 失败分类是否允许人工纠偏回写（后续规则/LLM 调优）？
3. 功能缺陷自动建单开关是否需要？本轮人工确认。
4. 测试套件最终形态（迁回回归集 vs 保留 V2 并 V3.1 平行新增）？
5. JMeter 形态：本地进程 vs 容器 runner？JMX 安全策略？
6. 执行日志保留时长/是否独立表？
7. 用例库下一阶段是否需要分组折叠/保存视图/批量操作？
8. GitHub 公开范围与截图脱敏规范？

## 11. 需求追踪矩阵
| 点 | 摘要 | 落地 | 状态 |
| :--- | :--- | :--- | :--- |
| 1 | 记录/复盘/随 V3 打包 GitHub | docs/v3 全套 + 打包清单 | 完成 |
| 2 | 请求体表单增删 + 原版切换 | V3BodyEditor + 接口弹窗/检查器 | 完成 |
| 3 | AI-MCP 安全操作编排 | 提案表/API/审批/MCP server/UI/演示；仅追加新用例、无删除 | 计划完成（待评审；字段级/自动回滚见 backlog） |
| 4 | 定时巡检、JMeter 预留、套件是否冲突 | 适配器注册表 + 三页面说明 + 套件关系分析（保留为回归集） | 计划预留/分析（待评审）；真实调度/JMeter 仍 P1 |
| 5 | 用例库规模化且保留风格 | 模块搜索树 + 分页 + 密度 + 联动 | 计划完成（待评审；服务端分页后续） |
| 6 | 执行日志/失败分类/缺陷证据/公共组件 | 引擎日志 + 分类 + 缺陷弹窗 + SVG 快照 + V2 缺陷联动 + 公共组件页 | 计划完成（待评审；真实截图/JMeter 等适配器预留） |

> 下一步：按第 6 节执行编码；完成后补 [03-implementation-notes.md](./03-implementation-notes.md) 与 [04-retrospective.md](./04-retrospective.md)。
