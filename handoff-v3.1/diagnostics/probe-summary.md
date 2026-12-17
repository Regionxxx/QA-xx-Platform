# 隔离 probe 摘要（端口 8010，独立 DB；已停止；未影响 8000/5173）

- 准备：复制 `backend/qa_platform.db` → `.../qa-v3-demo/handoff-probe/probe.db`；跑 `seed_v3_demo.py`；env.base_url 改 `http://127.0.0.1:8010`；另起 uvicorn 8010。
- workspace：10 用例 / 8 接口 / 10 模块；日报 10 / 3 / 7；case-010 初始 not_started，queryOrder 覆盖断言 `$.data.status = CANCELLED`。
- adapters：components [log_capture, db_readonly, evidence_defect, ai_mcp]；adapters [jmeter, scheduler, webhook, jenkins, screenshot] 全 reserved。
- manifest：7 工具（只读+提案）；无 apply/delete/approve；safety allow_delete=false/human_approval_required=true。
- case-001：passed 2/2；153 条日志；trace/actor/env 正常；failure_analysis.overall=None。
- case-010 原种子：400 变量引用校验失败（缺 pushCoupon 图断）；**种子 bug**。
- probe 临时补图（复制 case-004 编排 + 错误断言）后 case-010：failed 1/2；59 条日志；overall=functional_bug；failures=[queryOrder / functional_bug / 业务断言未通过（HTTP 200）]；reason 期望 CANCELLED 实际 PAID；trace/actor 正常。
- capture_logs=false：execution_logs=[]、run_meta.capture_logs=false、failure_analysis 仍 functional_bug。
- AI：demo-proposal pending；工作区不变；approve → 新用例 case-ai-2123b354；cases 10→11；interfaces 与既有 cases 不变；重复 approve 409；reject → rejected。
- 未验证：权限角色、恶意 payload、MCP server、缺陷联动、前端构建/浏览器。

> 详细过程见 `../03-当前状态与诊断结果.md`。