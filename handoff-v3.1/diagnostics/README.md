# diagnostics · 诊断摘要（2026-12-17）

本目录保存交接时的只读诊断结果，便于 GPT 复现/验证。详细信息见 `../03-当前状态与诊断结果.md`。

- `vue-tsc-errors.txt`：8 个 TS 错误原文（草稿状态）。
- `backend-tests.txt`：`test_v3_workbench.py` 4 passed 摘要。
- `probe-summary.md`：隔离 8010 探针结果（含 case-010 种子 bug 与补图后的成功结果、AI-MCP 流程）。

- 未运行：Vite build、浏览器走查、`test_v3_triage.py`/`test_v3_ai_mcp.py`（不存在）、MCP server、V2 回归（V3.1 草稿状态）。
- 当前运行服务：5173/8000 仍是 V3.0；probe 8010 已停止。