# V3.1 实现记录与验证证据（占位）

> **状态：待评审确认并执行后填写。** 当前 V3.1 尚未编译、未测试、未部署；本文不是完成记录。  
> 评审通过后，将按下表回填实际实现、命令、结果与证据；同时更新 [04-retrospective.md](./04-retrospective.md)。

## 待回填清单

- [ ] 后端：新增/修改文件与 API 清单（AI-MCP、执行日志/失败分类、适配器、case-010）
- [ ] 后端测试：test_v3_workbench / test_v3_triage / test_v3_ai_mcp / V2 回归 的实际结果
- [ ] 前端：V3BodyEditor、V3CasesView、V3DataPanel/V3FailureReportDialog、V3AiMcpView、V3ToolboxView、Schedules/Perf/Suites 说明条
- [ ] `vue-tsc --noEmit` 与 Vite 构建结果
- [ ] API 冒烟：case-001 通过、case-010 失败→执行日志/失败分类、capture_logs 开关、AI 提案创建/审批/驳回/非法 payload、适配器清单
- [ ] 浏览器走查：请求体 JSON↔表单类型保持、用例库分页/树选/密度、执行日志与转缺陷、AI 协作页、公共组件页、暗色
- [ ] 演示环境：重置种子、服务重启、演示账号、已知边界
- [ ] docs/v3/README、根 README/CHANGELOG、打包清单最终同步

## 关联文档
- [评审版 README](./README.md)
- [预案分析](./01-iteration-plan-analysis.md)
- [当前草稿状态](./02-draft-artifacts-and-cleanup.md)
- [复盘草稿](./04-retrospective.md)