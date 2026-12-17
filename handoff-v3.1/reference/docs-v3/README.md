# QA-xx-Platform · V3 文档中心

> **当前状态：V3.0 已实现并运行；V3.1 处于预案评审阶段，尚未执行/编译/部署。**  
> 用户要求“先写预案文档让我看完后再执行”。请先看 [v3.1/README.md](./v3.1/README.md)（一页读懂版），再按需阅读 00/01/02/04。  
> 工作区里有此前过早启动实现留下的未编译代码草稿（未提交/未部署），运行服务仍是 V3.0；见 [v3.1/02-draft-artifacts-and-cleanup.md](./v3.1/02-draft-artifacts-and-cleanup.md)。

## 阅读顺序（建议）

1. **[v3.1/README.md](./v3.1/README.md)**：V3.1 评审版总览 —— 6 点想法、关键取舍、范围分层、待确认问题、回复方式。
2. [v3.1/00-feedback-and-ideas.md](./v3.1/00-feedback-and-ideas.md)：你的原话/截图信息、需求与问题记录（append-only）。
3. [v3.1/01-iteration-plan-analysis.md](./v3.1/01-iteration-plan-analysis.md)：详细预案——逐项方案、威胁模型、API/数据契约、文件影响地图、验收清单、风险。
4. [v3.1/02-draft-artifacts-and-cleanup.md](./v3.1/02-draft-artifacts-and-cleanup.md)：当前未编译草稿清单与处置选项。
5. [v3.1/04-retrospective.md](./v3.1/04-retrospective.md)：复盘草稿 + 本次“先文档后执行”偏差记录。

## 目录结构

```text
docs/v3/
  README.md                          # 本页：V3 文档总入口
  PRD-v3.0-final.md                  # V3.0 PRD 定稿 v1.1 原文归档
  v3.0/                              # 已完成并运行的 V3.0 首轮归档
    README.md
    implementation.md                # V3.0 实现说明（与 docs/07 同步）
  v3.1/                              # 预案评审中
    README.md                        # 先看这篇：评审版总览
    00-feedback-and-ideas.md         # 原话/需求/问题记录
    01-iteration-plan-analysis.md    # 详细预案分析
    02-draft-artifacts-and-cleanup.md
    03-implementation-notes.md       # 占位：执行后回填
    04-retrospective.md              # 复盘草稿
```

## V3.0 首轮（已完成，当前可体验）

- 快速启动与演示路径：[docs/07-v3-workbench.md](../07-v3-workbench.md)。
- 实现说明归档：[v3.0/implementation.md](./v3.0/implementation.md)。
- PRD：[PRD-v3.0-final.md](./PRD-v3.0-final.md)。
- 演示账号：`qa_lead / password123`（管理员）；当前 5173/8000 运行中。

## V3.1 预案里计划做什么（待评审确认）

| 入口/能力 | 规划路径 | 状态 |
| :--- | :--- | :--- |
| 请求体 JSON ↔ 表单切换 | 接口维护弹窗 + 节点检查器 | 预案 |
| AI 协作（MCP 提案制） | `/ai-mcp` + MCP stdio server | 预案 |
| 公共组件 | `/toolbox`：日志采集开关、数据库只读查询/提取/使用、证据/缺陷入口、适配器注册表 | 预案 |
| 用例库规模化 | `/test-cases`：模块搜索树、分页、密度切换 | 预案 |
| 执行日志/失败研判/缺陷 | `/orchestration` 执行日志 Tab、`case-010`、`/defects` | 预案 |
| 定时巡检 / 性能 / 套件说明 | `/schedules`、`/perf`、`/suites`（预留与关系说明） | 预案（真实能力 P1） |

## 现在需要你做的

- 阅读 [v3.1/README.md](./v3.1/README.md) 与 [01-iteration-plan-analysis.md](./v3.1/01-iteration-plan-analysis.md)（重点第 3、4、5、10 节）。
- 回复：**按预案执行** / **修改点**（审批权限、自动建单、套件去留、JMeter 形态、主线优先级等）/ **先只保留文档并回退代码草稿**。
- 在你确认前：不继续实现、不编译、不重启服务；当前 V3.0 演示不受影响。

## GitHub 打包说明（待执行后再最终确认）

- 本轮（V3.1）尚无可交付代码；评审通过并执行后，将补全 `03-implementation-notes.md`、根 README/CHANGELOG，并给出最终提交清单。
- 通用原则：提交 `docs/v3/**`、V3/V3.1 相关 `backend/app/**`、`backend/scripts/**`、`backend/tests/**`、`frontend/src/**`；不要提交 `node_modules/`、`dist/`、`*.db*`、临时构建配置（如 `vite.v3.config.mjs`）、`.review/` 临时脚本、JWT/Token/密钥。
- 当前沙箱禁止写 `.git/index.lock`，git 提交需在正常权限终端或授权后执行；详见 [v3.1/README.md](./v3.1/README.md) 与最终交付说明。