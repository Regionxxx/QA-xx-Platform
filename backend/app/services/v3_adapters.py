from __future__ import annotations

"""V3 public component & adapter registry.

The registry is the single discoverable place for reusable capabilities (ready)
and reserved extension points (JMeter, scheduler, webhook, CI, screenshots).
It is exposed through GET /projects/{pid}/v3/adapters and rendered in the
"公共组件" page, so developers know exactly where to plug in new engines.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_adapter_registry() -> Dict[str, Any]:
    """Return the public component/adapter manifest (static + extension contracts)."""
    components: List[Dict[str, Any]] = [
        {
            "key": "log_capture",
            "name": "执行日志采集",
            "status": "ready",
            "kind": "observability",
            "summary": "运行期间按 run/row/node/attempt 阶段采集结构化日志、traceId 与操作人/环境信息；支持开始/关闭提取。",
            "entry": "/orchestration → 运行日志 → 执行日志",
            "contract": {
                "start": "设置 logCaptureEnabled=true，运行请求携带 capture_logs=true",
                "stop": "设置 logCaptureEnabled=false，运行请求携带 capture_logs=false（当次不采集）",
                "output": "run.execution_logs[] + run.run_meta + run.failure_analysis",
                "masking": "Authorization / Cookie / Token / 密码沿用脱敏规则；日志只记摘要",
            },
            "reuse": ["工作台执行日志 Tab", "公共组件页", "AI-MCP 只读运行摘要"],
            "docs": "docs/v3/01-iteration-plan-analysis.md#36-执行日志失败研判缺陷上报与公共组件对应-f6",
        },
        {
            "key": "db_readonly",
            "name": "数据库只读提取 / 查询 / 使用",
            "status": "ready",
            "kind": "data",
            "summary": "只读 SELECT/WITH 查询本地测试库；结果可仅查询、映射为数据行提取，或用于当前用例静态/动态数据与断言模板。",
            "entry": "/toolbox · /orchestration 数据面板",
            "contract": {
                "api": "POST /api/v1/projects/{pid}/v3/db/preview",
                "modes": ["query", "extract", "use"],
                "guard": "单条 SELECT/WITH；拦截 DML/DDL/多语句；默认最多 500 行",
                "use_actions": ["复制 JSON/CSV/SQL", "写入当前用例静态数据", "设为当前用例动态提取", "复制为 SQL 断言模板"],
            },
            "reuse": ["工作台数据面板", "公共组件页", "运行时动态提取配置"],
            "docs": "docs/v3/01-iteration-plan-analysis.md#364-公共组件页与注册表",
        },
        {
            "key": "evidence_defect",
            "name": "失败证据快照与缺陷上报",
            "status": "ready",
            "kind": "evidence",
            "summary": "失败运行自动生成可解释的失败分类与运行现场 SVG 证据快照；人工确认后写入 V2 缺陷中心并同步日志/请求/响应/断言/SQL 证据。",
            "entry": "/orchestration → 执行日志 → 转缺陷；/defects",
            "contract": {
                "evidence": ["execution_logs", "failure_analysis", "request/response/assertions/sql_evidence", "SVG snapshot"],
                "target": "V2 缺陷与研判中心（v2Workspace.defects）",
                "manual_gate": "不自动建单；缺陷弹窗可调整分类/严重级后提交",
            },
            "reuse": ["执行日志 Tab", "缺陷与研判", "未来定时巡检/CI 失败回流"],
            "docs": "docs/v3/01-iteration-plan-analysis.md#363-缺陷上报",
        },
        {
            "key": "ai_mcp",
            "name": "AI-MCP 安全提案",
            "status": "beta",
            "kind": "collaboration",
            "summary": "AI 只读查询用例/接口/运行，并提交新用例草案提案；人工审批后才追加新用例，不提供删除或修改既有资产的工具。",
            "entry": "/ai-mcp",
            "contract": {
                "mode": "proposal-only",
                "manifest": "GET /api/v1/projects/{pid}/v3/ai-mcp/manifest",
                "mcp_server": "backend/scripts/v3_mcp_server.py",
                "guard": "无删除/无直接写/无审批工具；审批仅 admin 或项目 owner；应用只追加新用例",
            },
            "reuse": ["AI 协作页", "外部 MCP Client", "未来需求拆解/回归集生成"],
            "docs": "docs/v3/01-iteration-plan-analysis.md#33-ai-mcp-安全协作对应-f3",
        },
    ]

    adapters: List[Dict[str, Any]] = [
        {
            "key": "jmeter",
            "name": "JMeter 性能执行适配器",
            "status": "reserved",
            "phase": "P1",
            "kind": "performance",
            "summary": "将性能压测从内置异步引擎扩展为可插拔执行引擎；JMeter 作为独立 runner 执行 JMX 并回传 JTL/HTML 报告。当前仅预留契约与提醒，不执行真实 JMeter。",
            "target": "/perf",
            "contract": {
                "engine": "jmeter",
                "input": {
                    "jmx_path": "string（上传/仓库内 .jmx 路径）",
                    "target_url": "string（覆盖测试环境 base_url）",
                    "threads": "int",
                    "ramp_up_seconds": "int",
                    "duration_seconds": "int",
                    "env_vars": "record<string,string>（例如 QA_TOKEN、BASE_URL）",
                },
                "output": {
                    "samples": "int",
                    "error_rate": "number",
                    "p95_ms": "number",
                    "p99_ms": "number",
                    "rps": "number",
                    "raw_jtl_path": "string",
                    "report_html_path": "string",
                    "logs": "string[]",
                },
                "extension_points": [
                    "backend/app/services/v3_perf_engine.py（新增 V3PerfEngineAdapter 协议）",
                    "独立 runner 进程/容器（禁止在 API 进程内直接执行 javac/java）",
                    "PerfView.vue 引擎选择 + 报告入库（复用 V3Run/证据/日报）",
                ],
                "security": [
                    "JMX 白名单校验，拒绝任意 BeanShell/JSR223 执行不可信代码",
                    "target_url 受环境 base_url/SSRF 守卫约束",
                    "JTL/HTML 报告大小与保留期限制",
                ],
            },
            "reuse": ["性能压测中心", "未来 CI/定时巡检性能任务"],
        },
        {
            "key": "scheduler",
            "name": "APScheduler · V3 编排定时巡检",
            "status": "reserved",
            "phase": "P1",
            "kind": "scheduling",
            "summary": "当前 V2 模块级巡检可用；V3 编排尚未接入定时调度。预留选择 V3 用例、scope、Cron、失败重跑、回写开关与通知事件。",
            "target": "/schedules",
            "contract": {
                "trigger_type": "schedule",
                "task": "{task_id, project_id, case_id, env_id, scope, cron, retry, write_back, webhook}",
                "run": "调用现有 run_orchestration；写入 V3Run(trigger_type=schedule, task_id)",
                "write_back": "false 时不计入日报/不改用例主状态；true 时按 5.5/7.11 口径",
                "events": ["run_started", "run_finished", "run_failed"],
            },
            "reuse": ["V2 定时巡检页", "V3 日报", "Webhook 通知组件"],
        },
        {
            "key": "webhook",
            "name": "Webhook / IM 告警通知",
            "status": "reserved",
            "phase": "P1",
            "kind": "notification",
            "summary": "统一钉钉/企业微信/飞书/自定义 Webhook 事件发送；供定时巡检失败、缺陷分派、CI 门禁失败复用。",
            "target": "/schedules · /defects",
            "contract": {
                "events": ["run_failed", "defect_created", "defect_assigned", "ci_gate_failed"],
                "payload": "{event, project_id, case_id, run_id, defect_id, summary, evidence_url}",
                "retry": "指数退避 + 幂等键（event + resource_id + attempt）",
            },
            "reuse": ["V2 缺陷通知模拟", "定时巡检", "CI 门禁"],
        },
        {
            "key": "jenkins",
            "name": "Jenkins / CI 异步门禁",
            "status": "reserved",
            "phase": "P1",
            "kind": "ci",
            "summary": "Jenkins 触发 V3 回归执行、异步等待结果并回写门禁结论；当前仅保留附录 I 契约。",
            "target": "/reports · /toolbox",
            "contract": {
                "trigger": "POST /api/v1/.../v3/ci/runs（待建）",
                "auth": "项目级 CI Token（Scope: v3:run + v3:read）",
                "callback": "run_finished → gate pass/fail；证据链接与报告",
            },
            "reuse": ["Jenkins Pipeline", "V3 回归集（未来）"],
        },
        {
            "key": "screenshot",
            "name": "真实截图 / 录屏证据适配器",
            "status": "reserved",
            "phase": "P1",
            "kind": "evidence",
            "summary": "API 运行当前自动生成 SVG 现场快照；真实浏览器/UI 执行截图与录屏由本适配器接入（Playwright 等），供执行日志与缺陷证据复用。",
            "target": "/toolbox · /orchestration · /defects",
            "contract": {
                "input": "{run_id, case_id, node_id, format: 'png'|'webp'|'mp4', selector?}",
                "output": "{label, mime, data_url | url, width, height, captured_at}",
                "storage": "对象存储/临时目录 + 缺陷证据引用；遵循脱敏与保留策略",
            },
            "reuse": ["失败证据快照", "缺陷附件", "UI 自动化报告"],
        },
    ]

    return {
        "schema_version": 1,
        "generated_at": _now_iso(),
        "notes": [
            "status=ready 表示本轮已可用；status=beta 表示可用但能力边界仍会演进；status=reserved 表示仅预留契约与提醒，尚未执行真实能力。",
            "公共组件应保持单一职责、明确 props/emits 或 API 契约、无隐式提权；新增适配器请同时更新本注册表与 docs/v3。",
        ],
        "components": components,
        "adapters": adapters,
    }
