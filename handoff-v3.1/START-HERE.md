> **2026-12-17 已归档**　以下为接手前的历史记录。当前版本见 [V3.1 实现与验收](../docs/v3/v3.1/03-implementation-notes.md)。case-010 现为含发券的六节点流程。

# V3.1 交接包 · START HERE

> 用途：把 **QA-xx-Platform V3.1 迭代剩余工作**完整移交给 GPT（或任何接手的工程师）。  
> 生成时间：2026-12-17（Asia/Shanghai）  
> 当前状态：V3.0 代码/文档已完成；V3.1 预案已写、草稿已部分生成但**未完成/未编译/未部署**。  
> **服务状态更新：交接时用户已手动停止 5173 前端与 8000 后端后台任务（两个端口当前均未监听）；按 `05` 的步骤重启即可。**

## 1. 怎么交给 GPT（两种方式）

- **方式 A（推荐，GPT 能访问代码环境）**：把整个仓库 `qa-platform-local/` 交给/挂载给 GPT；让它先读 `handoff-v3.1/START-HERE.md` 与 `handoff-v3.1/01-GPT交接任务书.md`。也可用本包中的 `HANDOFF-V3.1-ALL-IN-ONE.md` 作为开场上下文。
- **方式 B（只上传资料）**：上传整个 `handoff-v3.1/` 文件夹（或单文件 `HANDOFF-V3.1-ALL-IN-ONE.md`）给 GPT。注意：**源代码在仓库 `qa-platform-local/` 中，本文件夹只含文档、诊断、参考副本与工具脚本，不重复拷贝全部源码**；若 GPT 不能访问仓库，请同时提供仓库源码（例如压缩后的仓库不含 node_modules），否则无法完成编码。
- 给 GPT 的第一句话可用：**“请阅读 handoff-v3.1/01-GPT交接任务书.md 与 docs/v3/v3.1/README.md，按预案完成 V3.1 剩余实现、测试、构建、浏览器验证与文档收尾；安全红线见 06。”**

## 2. 当前最重要的 6 个事实

1. **运行中的演示是 V3.0**：前端 http://127.0.0.1:5173，后端 http://127.0.0.1:8000；账号 `qa_lead / password123`；初始 9 条用例 / 8 接口 / 10 模块。V3.1 草稿未构建/未部署，不会出现在页面。
2. **工作区是 V3.0 未提交改动 + V3.1 草稿混合**：分支 `feature/v3.0-implementation`，基于提交 `f5e51a0`，未 commit/未 push；沙箱禁止写 `.git/index.lock`，所以提交要在正常权限终端或授权后做。**不要 `git checkout .` / `git reset --hard` / 删除未跟踪文件**，否则丢 V3.0 + V3.1。
3. **后端草稿大体可用**：Python 语法检查全 OK；`test_v3_workbench.py` 4 passed；隔离端口 8010 实测：adapters/manifest、case-001（2/2，153 条执行日志，trace/actor 正常）、AI 演示提案→审批（新增 1 条、既有接口/用例不变、重复审批 409）→驳回、capture_logs 关闭无日志、失败分类 functional_bug 都正常。
4. **唯一已定位的后端功能性阻塞**：`case-010` 种子编排无效——`v3_seed.py` 少了 `pushCoupon` 依赖；修复建议见 07 第 1 条。隔离环境临时补图后，case-010 能稳定失败并给出 functional_bug/queryOrder/59 条日志。
5. **前端接近可编译**：所有草稿 SFC 编译通过；`vue-tsc --noEmit` 仅 8 个错误（3 个文件：V3DbWorkbench、ToolboxView、FailureReportDialog）；未构建、未浏览器走查。
6. **缺失项**：`test_v3_triage.py`、`test_v3_ai_mcp.py` 未写；MCP server 未实测；V3.1 构建/重启/浏览器验证/文档 03 回填/CHANGELOG/收尾未做。

## 3. 交接包内容

| 文件 | 用途 |
| :--- | :--- |
| [01-GPT交接任务书.md](./01-GPT交接任务书.md) | **给 GPT 的任务书**：角色、6 点需求、状态、默认决策、DoD、安全红线、首步问题、交付物 |
| [02-需求与原话.md](./02-需求与原话.md) | 用户 6 点原话、方案摘要、待确认问题 |
| [03-当前状态与诊断结果.md](./03-当前状态与诊断结果.md) | 已实测通过/失败/未验证的事实、命令与结果、环境路径、服务状态 |
| [04-代码地图与草稿清单.md](./04-代码地图与草稿清单.md) | 架构、关键文件、V3.0/V3.1 文件清单、共享改动、构建/沙箱补丁、契约摘要 |
| [05-环境-启动-构建-测试指南.md](./05-环境-启动-构建-测试指南.md) | 正常环境与沙箱环境的启动/DB/构建/测试/MCP/浏览器验证/重启/Git 命令 |
| [06-验收清单与安全红线.md](./06-验收清单与安全红线.md) | 验收 checklist、安全不可做项、待用户确认问题与默认值 |
| [07-已知问题-未完成项-下一步.md](./07-已知问题-未完成项-下一步.md) | 按优先级列出的 TODO、精确文件与修复建议 |
| [HANDOFF-V3.1-ALL-IN-ONE.md](./HANDOFF-V3.1-ALL-IN-ONE.md) | **单文件总集**：适合直接上传/粘贴给 GPT（含以上核心内容 + 参考摘要） |
| [reference/](./reference/) | 参考副本：PRD、V3.1 预案/原话/草稿状态/复盘、V3.0 实现与快速启动 |
| [tools/](./tools/) | 辅助脚本：V3.1 API smoke、隔离 probe、静态服务、沙箱 Vite 配置、说明 |
| [diagnostics/](./diagnostics/) | 诊断摘要与关键检查结果 |

## 4. 建议 GPT 的第一轮动作

1. 读 `01-GPT交接任务书.md`、`docs/v3/v3.1/README.md`、`01-iteration-plan-analysis.md`、本目录 `03`/`04`/`05`/`06`/`07`。
2. 修复 `case-010` 种子依赖与 8 个 TS 错误；跑 `vue-tsc` 与后端测试。
3. 补 `test_v3_triage.py`、`test_v3_ai_mcp.py`；跑 API smoke（含权限/恶意 payload/MCP）。
4. 构建前端并重启（用隔离/probe 先验证，最终切 8000/5173 与干净 DB），做浏览器全链路验证；修 UI 问题。
5. 回填 `docs/v3/v3.1/03`、更新 04/README/CHANGELOG/本交接包；重置演示数据；提交/打包。

## 5. 重要路径速查

- 仓库：`D:/xjx/test/study/agent/qa-platform-local`
- 文档：`qa-platform-local/docs/v3/`（评审总览 `v3.1/README.md`、预案 `v3.1/01-iteration-plan-analysis.md`）
- 当前 V3.1 计划/草稿状态：`docs/v3/v3.1/02-draft-artifacts-and-cleanup.md`
- 运行中的临时 DB/构建（可能随会话清理）：`C:/Users/ADMINI~1/AppData/Local/Temp/dsh-iD2YQQ/qa-v3-demo/`
- Python 虚拟环境：`D:/xjx/test/Gemini-data/QA-xx-Platform/.venv/Scripts/python.exe`
- Node：`D:/xjx/nodejs/node.exe`
- 静态前端服务脚本：`tools/serve_v3.mjs`（支持 env `V3_DIST`）
- 交接包完整单文件：`HANDOFF-V3.1-ALL-IN-ONE.md`

> 如果 GPT 只拿到本文件夹（拿不到代码），请先让它输出“需要哪些源码文件/如何在代码环境继续”，或让用户把 `qa-platform-local` 源码（不含 node_modules）一并提供；只凭文档无法完成编译/验收。
## 6. 压缩包（可选）

- 当前交接资料已统一放在 `handoff-v3.1/` 文件夹；单个文档见 `HANDOFF-V3.1-ALL-IN-ONE.md`。
- 本次沙箱禁止在仓库/工作区外写 ZIP，所以未自动生成压缩包；你可以在正常终端运行：`pwsh -File handoff-v3.1/tools/make-handoff-zip.ps1`（生成 `handoff-v3.1.zip` 与含源码的 `qa-platform-local-handoff-v3.1.zip`），或直接右键压缩 `handoff-v3.1/`。
