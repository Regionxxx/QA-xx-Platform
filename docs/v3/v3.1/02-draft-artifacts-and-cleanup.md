# V3.1 实施前草稿归档

> 以下为历史交接快照。当前结果见 [实现记录](03-implementation-notes.md)。

> 记录时间：2026-12-17（评审阶段）  
> 结论：V3.1 **尚未执行、尚未编译、尚未部署**；当前运行中的 5173/8000 仍是 V3.0。  
> 本文只做状态透明记录，不构成“已实现”声明。

## 1. 现在运行的是什么

- 5173 前端：上一版 V3.0 构建产物（临时静态服务，由本次会话维护）。
- 8000 后端：上一版 V3.0 进程（旧代码已加载在内存中；未重启）。
- 演示数据库：V3.0 初始态（9 条用例 / 8 接口 / 10 模块；未执行 V3.1 的 case-010 重置或新接口调用）。
- 因此：即使工作区里有 V3.1 草稿，**你现在打开 5173 看到的仍是 V3.0**，不会看到半成品。

## 2. 为什么会有草稿

- 用户要求“先写预案文档分析，再执行编译”。我写完 00/01/PRD 归档后，误以为可以同时启动实现；于是修改了共享脚手架并派发了并行子任务。
- 用户及时纠正“等等，我是说先写文档让我看完后再执行”；我立即停止实现/编译/部署，并回退根 README/CHANGELOG 的“V3.1 已落地”表述。
- 随后并行子任务全部因 QUOTA 中断（无收尾报告）；它们留下了一些未编译文件。
- 这些文件没有被构建、没有被测试、没有被提交、没有被加载到运行服务中。

## 3. 草稿清单（全部未编译/未验证，不可视为交付）

### 3.1 主 Agent 修改/新增的共享脚手架（V3.1 草稿）
- 后端：`backend/app/models/entities.py`（新增 V3AiProposal）、`backend/app/main.py`（注册 v3_ai/v3_public）、`backend/app/api/v1/v3_public.py`、`backend/app/api/v1/v3_ai.py`（被并行子任务覆盖为较大草稿）、`backend/app/services/v3_adapters.py`、`backend/app/services/v3_seed.py`（新增 case-010）、`backend/tests/test_v3_workbench.py`（更新为 10 条用例 + adapters 断言）。
- 前端：`frontend/src/api/client.ts`（新增 adapters/AI-MCP 方法）、`frontend/src/stores/v3Workspace.ts`（logCaptureEnabled/hydrateLatestRun/capture_logs）、`frontend/src/router/index.ts`（/ai-mcp、/toolbox）、`frontend/src/layout/MainLayout.vue`（导航项、测试套件（回归集））、`frontend/src/components/v3/V3LogCaptureSwitch.vue`（新）。
- 文档：`docs/v3/` 全部（评审中）、根 README/CHANGELOG 已回退 V3.1 已落地表述。

### 3.2 子任务留下、未编译的草稿（可能不完整/有类型错误）
- 请求体编辑器：`frontend/src/components/v3/V3BodyEditor.vue`（新）、`V3InterfaceDialog.vue`、`V3Inspector.vue`（已改但未验证）。
- 用例库规模化：`frontend/src/views/V3CasesView.vue`（已改但未验证）。
- 执行日志后端：`backend/app/services/v3_triage.py`（新）、`backend/app/services/v3_exec.py`、`backend/app/api/v1/v3.py`（已改但未跑测试）。
- 日志/缺陷 UI：`frontend/src/components/v3/V3DataPanel.vue`、`V3FailureReportDialog.vue`（新）、`frontend/src/utils/v3Evidence.ts`（新）、`v2Workspace.ts`、`DefectsView.vue`（部分修改，未验证）。
- AI-MCP：`backend/app/api/v1/v3_ai.py`、`backend/scripts/v3_mcp_server.py`（新）、`frontend/src/views/V3AiMcpView.vue`（新，较大）。
- 公共组件/预留说明：`frontend/src/views/V3ToolboxView.vue`（新）、`frontend/src/components/v3/V3DbWorkbench.vue`（新）、`SchedulesView.vue`、`PerfView.vue`、`SuitesView.vue`（部分修改）。
- 未完成：`test_v3_triage.py`、`test_v3_ai_mcp.py` 尚未生成；`docs/v3/v3.1/03-implementation-notes.md` 为占位；前端未 `vue-tsc`/未构建；后端未跑新测试、未重启。

## 4. 处置选项（等你确认）

| 选项 | 说明 | 适合 |
| :--- | :--- | :--- |
| **A. 暂保留草稿、不部署（当前默认）** | 保留工作区文件供后续继续；不动运行服务、不提交；你看文档时不受影响。确认执行后再整理/编译；也可随时改选 B/C。 | 你还在评审，不想现在丢掉已写的草稿 |
| **B. 只保留文档，回退代码草稿** | 保留 `docs/v3/` 与运行中的 V3.0 服务；回退/移除 V3.1 代码草稿（需仔细区分 V3.0 未提交改动，避免误删）。 | 你希望仓库当前只体现 V3.0 + 评审文档 |
| **C. 确认并执行** | 按 01 预案完成剩余实现、集成、编译、测试、浏览器验证、文档 03/04、重置演示与交付；再讨论 git 打包。 | 你认可预案后 |

推荐：**先 A 评审；若确认部分范围，可按部分执行；若决定不做/重做，再选 B 清理**。

## 5. 运行服务与回滚说明

- 本轮未执行 V3.1 构建/重启，因此无需回滚运行服务；当前仍是 V3.0。
- 若需要立即回退代码草稿（选 B），主 Agent 需逐项区分 V3.0 未提交改动与 V3.1 草稿，建议在确认后由主 Agent 执行并再次核对运行服务。
- 当前工作区（`git status`）同时包含 V3.0 未提交代码与 V3.1 草稿，**不能直接用 `git checkout .` 清理**，否则会丢失 V3.0 实现。

## 6. 相关文档
- 评审入口：[README.md](./README.md)
- 详细预案：[01-iteration-plan-analysis.md](./01-iteration-plan-analysis.md)
- 过程记录与复盘草稿：[04-retrospective.md](./04-retrospective.md)
