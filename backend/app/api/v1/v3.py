from __future__ import annotations

"""V3.0 workbench APIs: workspace, interface debug, orchestration runs, manual marks, runs and daily report."""

import copy
import hashlib
import json
import re
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import (
    Environment,
    Project,
    User,
    V3CaseEvent,
    V3DemoCoupon,
    V3DemoMember,
    V3DemoOrder,
    V3DemoSubscription,
    V3Run,
    V3Workspace,
)
from app.services.v3_components import validate_assets
from app.services.v3_exec import (
    V3PreflightError,
    debug_interface,
    evidence_view,
    execute_readonly_sql,
    run_orchestration,
)
from app.services.v3_report import build_daily_report
from app.services.v3_seed import seed_v3_workspace
from app.services.v3_triage import analyze_run_failures

router = APIRouter(tags=["V3.0 Automation Workbench"])
from app.api.v1.records import router as records_router
from app.services.http_session import profiles
router.include_router(records_router)

PASSED_STATUSES = {"auto_passed", "manual_passed"}
_OP_NAME_RE = re.compile(r"^[a-z][A-Za-z0-9]*$")


class WorkspaceSaveRequest(BaseModel):
    payload: Dict[str, Any]


class DebugRequest(BaseModel):
    upstream: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    env_id: Optional[int] = None
    data: Dict[str, Any] = Field(default_factory=dict)
    overrides: Dict[str, Any] = Field(default_factory=dict)


class RunRequest(BaseModel):
    env_id: Optional[int] = None
    mode: str = Field(default="batch")
    row_id: Optional[str] = None
    first_row_trial: bool = True
    scope: str = Field(default="all")
    write_back: bool = True
    capture_logs: bool = True
    selection: Optional[List[str]] = None
    journal_key: Optional[str] = Field(default=None,max_length=64)
    inputs: Dict[str, Dict[str, str]] = Field(default_factory=dict)


class MarkRequest(BaseModel):
    mark: str
    note: str = ""


class DbPreviewRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=4000)
    limit: int = 200


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _iface_behavior(iface: Dict[str, Any]) -> str:
    keys = ("method", "path", "headers", "query", "body", "body_type", "transfer", "assertions", "extractors")
    return json.dumps({k: iface.get(k) for k in keys}, sort_keys=True, ensure_ascii=False, default=str)


def _orch_json(case: Dict[str, Any]) -> str:
    # Adding diagnostic links must not invalidate a real result.
    flow = copy.deepcopy(case.get("orchestration") or {})
    for node in flow.get("nodes", []):
        node.pop("components", None)
        if node.get("mock_id") is None:
            node.pop("mock_id", None)
    return json.dumps(flow, sort_keys=True, ensure_ascii=False, default=str)


def _dataset_json(case: Dict[str, Any]) -> str:
    return json.dumps(case.get("dataset") or {}, sort_keys=True, ensure_ascii=False, default=str)


def _serialize_run(run: V3Run, include_results: bool = True) -> Dict[str, Any]:
    summary = run.summary if isinstance(run.summary, dict) else {}
    data = {
        "id": run.id,
        "project_id": run.project_id,
        "case_id": run.case_id,
        "case_title": run.case_title,
        "trigger_type": run.trigger_type,
        "mode": run.mode,
        "env_name": run.env_name,
        "base_url": run.base_url,
        "status": run.status,
        "total_rows": run.total_rows,
        "passed_rows": run.passed_rows,
        "failed_rows": run.failed_rows,
        "pass_rate": round((run.passed_rows / run.total_rows) * 100, 2) if run.total_rows else 0.0,
        "duration_ms": run.duration_ms,
        "summary": summary,
        "run_meta": summary.get("run_meta") or {},
        "failure_analysis": summary.get("failure_analysis") or {},
        "write_back": run.write_back,
        "first_row_trial": run.first_row_trial,
        "actor_id": run.actor_id,
        "actor_name": run.actor_name,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }
    if include_results:
        data["results"] = run.results or []
        data["dataset_snapshot"] = run.dataset_snapshot or []
        # Execution logs can be large: only expose them on detail/run responses, not lists.
        data["execution_logs"] = summary.get("execution_logs") or []
    return evidence_view(data)


def _serialize_event(ev: V3CaseEvent) -> Dict[str, Any]:
    return {
        "id": ev.id,
        "project_id": ev.project_id,
        "case_id": ev.case_id,
        "from_status": ev.from_status,
        "to_status": ev.to_status,
        "needs_retest": bool(ev.needs_retest),
        "source": ev.source,
        "actor_id": ev.actor_id,
        "actor_name": ev.actor_name,
        "note": ev.note,
        "run_id": ev.run_id,
        "created_at": ev.created_at.isoformat() if ev.created_at else None,
    }


async def _require_project(db: AsyncSession, project_id: int) -> Project:
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")
    return project


async def _resolve_env(db: AsyncSession, project_id: int, env_id: Optional[int]) -> Environment:
    if env_id is not None:
        env = (await db.execute(select(Environment).where(Environment.id == env_id))).scalar_one_or_none()
        if not env or env.project_id != project_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="测试环境不存在或不属于当前项目")
        return env
    env = (
        await db.execute(select(Environment).where(Environment.project_id == project_id).order_by(Environment.id.asc()))
    ).scalars().first()
    if not env:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前项目尚未配置测试环境，请先到「环境配置」创建环境")
    return env


async def _load_workspace(db: AsyncSession, project_id: int, current_user: User, create: bool = True) -> Optional[V3Workspace]:
    row = (await db.execute(select(V3Workspace).where(V3Workspace.project_id == project_id))).scalar_one_or_none()
    if row is not None:
        return row
    if not create:
        return None
    payload = await seed_v3_workspace(db, project_id, current_user)
    row = V3Workspace(project_id=project_id, payload=payload)
    db.add(row)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        row = (await db.execute(select(V3Workspace).where(V3Workspace.project_id == project_id))).scalar_one_or_none()
        if row is None:
            raise
    await db.refresh(row)
    return row


def _append_event(
    db: AsyncSession,
    project_id: int,
    case_id: str,
    old_status: Optional[str],
    new_status: str,
    needs_retest: bool,
    source: str,
    actor: User,
    note: str,
    run_id: Optional[int] = None,
) -> None:
    db.add(
        V3CaseEvent(
            project_id=project_id,
            case_id=case_id,
            from_status=old_status,
            to_status=new_status,
            needs_retest=bool(needs_retest),
            source=source,
            actor_id=actor.id,
            actor_name=actor.username,
            note=(note or "")[:1000],
            run_id=run_id,
            created_at=_now(),
        )
    )


def _normalize_on_save(
    old_payload: Dict[str, Any],
    new_payload: Dict[str, Any],
    current_user: User,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Compare old/new workspace, apply V3 derived rules (debug invalidation, needs-retest, orchestrating)
    and return (events_to_add, normalized_payload). Events are plain dicts consumed by the endpoint."""
    now_iso = _now_iso()
    payload = copy.deepcopy(new_payload)
    payload.setdefault("modules", [])
    payload.setdefault("interfaces", [])
    payload.setdefault("cases", [])
    payload.setdefault("schema_version", 3)
    payload.setdefault("meta", {})
    events: List[Dict[str, Any]] = []

    old_ifaces = {str(i.get("id")): i for i in (old_payload.get("interfaces") or [])}
    changed_ifaces = set()
    seen_ops = set()
    for iface in payload["interfaces"]:
        iid = str(iface.get("id") or "")
        if not iid:
            iid = f"if-{len(payload['interfaces'])}-{abs(hash(str(iface.get('op_name')))) % 100000}"
            iface["id"] = iid
        op_name = str(iface.get("op_name") or "").strip()
        if not op_name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="接口操作名不能为空")
        if op_name in seen_ops:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"接口操作名重复：{op_name}")
        seen_ops.add(op_name)
        if iface.get("method"):
            iface["method"] = str(iface["method"]).upper()
        iface.setdefault("debug_status", "undebugged")
        iface.setdefault("last_debug", None)
        iface.setdefault("created_at", now_iso)
        old_iface = old_ifaces.get(iid)
        if old_iface is not None and _iface_behavior(old_iface) != _iface_behavior(iface):
            changed_ifaces.add(iid)
            if old_iface.get("debug_status") == "debugged":
                iface["debug_status"] = "needs_debug"
                iface["last_debug"] = {
                    "status": "stale",
                    "passed": False,
                    "at": now_iso,
                    "source": "system",
                    "message": "接口行为字段已变更，原调试结论失效，需重新调试",
                }
            elif old_iface.get("debug_status") == "needs_debug":
                iface["debug_status"] = "needs_debug"
        iface["updated_at"] = now_iso

    old_cases = {str(c.get("id")): c for c in (old_payload.get("cases") or [])}
    for case in payload["cases"]:
        cid = str(case.get("id") or "")
        if not cid:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="测试用例缺少 ID")
        case.setdefault("title", "未命名用例")
        case.setdefault("module_id", None)
        case.setdefault("priority", "P1")
        case.setdefault("tags", [])
        case.setdefault("orchestration", {"nodes": [], "edges": []})
        case.setdefault("dataset", {"mode": "static", "source_mode": "manual", "rows": [], "extraction": {"sql": "", "field_map": {}}})
        case.setdefault("needs_retest", False)
        case.setdefault("pass_sublabel", None)
        case.setdefault("created_at", now_iso)
        case.setdefault("created_by", current_user.username)
        old_case = old_cases.get(cid)
        if old_case is None:
            case["status"] = case.get("status") or "not_started"
            if case["status"] == "not_started" and (case.get("orchestration") or {}).get("nodes"):
                case["status"] = "orchestrating"
            case["updated_at"] = now_iso
            continue

        old_status = str(old_case.get("status") or "not_started")
        old_needs = bool(old_case.get("needs_retest"))
        status_now = str(case.get("status") or old_status or "not_started")
        needs_now = bool(case.get("needs_retest", old_needs))
        orch_changed = _orch_json(old_case) != _orch_json(case)
        dataset_changed = _dataset_json(old_case) != _dataset_json(case)
        node_ifaces = {str(n.get("interface_id")) for n in (case.get("orchestration") or {}).get("nodes", [])}
        iface_affected = bool(node_ifaces & changed_ifaces)

        if old_status in PASSED_STATUSES:
            if orch_changed or dataset_changed or iface_affected:
                needs_now = True
                case["needs_retest_reason"] = (
                    "接口行为字段变更，需重新运行验证" if iface_affected and not (orch_changed or dataset_changed)
                    else "编排或数据发生可能影响结果的变更，需重新运行验证"
                )
            case["status"] = old_status
        else:
            if orch_changed and old_status == "not_started" and (case.get("orchestration") or {}).get("nodes") and status_now == "not_started":
                status_now = "orchestrating"
            case["status"] = status_now

        case["needs_retest"] = needs_now
        case["status"] = case.get("status") or old_status
        if case != old_case:
            case["updated_at"] = now_iso

        if case["status"] != old_status or needs_now != old_needs:
            if needs_now and not old_needs:
                note = case.get("needs_retest_reason") or "接口/编排/数据变更触发需复测"
            elif not needs_now and old_needs:
                note = "需复测标记已清除"
            elif old_status == "not_started" and case["status"] == "orchestrating":
                note = "首次保存编排"
            else:
                note = f"状态由 {old_status} 更新为 {case['status']}"
            events.append({
                "case_id": cid,
                "from_status": old_status,
                "to_status": case["status"],
                "needs_retest": needs_now,
                "source": "system",
                "note": note,
            })
    from app.services.v3_components import bind_journals
    prior={c["id"]:copy.deepcopy(c) for c in old_payload.get("cases",[])}
    for c in payload["cases"]:
        old=prior.get(c["id"])
        if old:
            try:
                bind_journals(old)
            except HTTPException:
                old=None
        bind_journals(c,old)
    validate_assets(payload)
    return events, payload


# ---------------------------------------------------------------------------
# Workspace
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/v3-workspace")
async def get_v3_workspace(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_project(db, project_id)
    row = await _load_workspace(db, project_id, current_user, create=True)
    from app.services.v3_components import bind_journals
    view=copy.deepcopy(row.payload) if row else None
    for c in (view or {}).get("cases",[]):
        try:
            bind_journals(c)
        except HTTPException:
            pass  # Leave ambiguous legacy drafts intact for manual repair.
    return ok({
        "project_id": project_id,
        "payload": view,
        "updated_at": row.updated_at.isoformat() if row and row.updated_at else None,
        "has_saved": row is not None,
    })


@router.put("/projects/{project_id}/v3-workspace")
async def save_v3_workspace(
    project_id: int,
    body: WorkspaceSaveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet", "tester")),
):
    await _require_project(db, project_id)
    row = await _load_workspace(db, project_id, current_user, create=False)
    old_payload = row.payload if row else {}
    events, normalized = _normalize_on_save(old_payload, body.payload, current_user)
    from app.api.v1.ui_actions import Revision
    for item in normalized["cases"]:
        for node in item.get("orchestration",{}).get("nodes",[]):
            if node.get("nodeType")=="UI_ACTION":
                version=await db.get(Revision,node["config"]["revision"])
                if not version or version.project!=project_id or not version.published:
                    raise HTTPException(400,"UI 动作未发布或不属于当前项目")
    for ev in events:
        _append_event(
            db, project_id, ev["case_id"], ev["from_status"], ev["to_status"], ev["needs_retest"], ev["source"], current_user, ev["note"]
        )
    if row is None:
        row = V3Workspace(project_id=project_id, payload=normalized)
        db.add(row)
    else:
        row.payload = normalized
    await db.commit()
    await db.refresh(row)
    return ok({
        "project_id": project_id,
        "payload": row.payload,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "events_added": len(events),
    }, message="saved")


@router.post("/projects/{project_id}/v3-workspace/reset-demo")
async def reset_v3_demo(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet", "tester")),
):
    await _require_project(db, project_id)
    await db.execute(delete(V3Run).where(V3Run.project_id == project_id))
    await db.execute(delete(V3CaseEvent).where(V3CaseEvent.project_id == project_id))
    # Also clear the built-in demo target data so repeat demos start from a clean membership chain.
    await db.execute(delete(V3DemoCoupon))
    await db.execute(delete(V3DemoOrder))
    await db.execute(delete(V3DemoSubscription))
    await db.execute(delete(V3DemoMember))
    payload = await seed_v3_workspace(db, project_id, current_user)
    row = (await db.execute(select(V3Workspace).where(V3Workspace.project_id == project_id))).scalar_one_or_none()
    if row is None:
        row = V3Workspace(project_id=project_id, payload=payload)
        db.add(row)
    else:
        row.payload = payload
    await db.commit()
    await db.refresh(row)
    return ok({"project_id": project_id, "payload": row.payload, "updated_at": row.updated_at.isoformat() if row.updated_at else None}, message="demo reset")


# ---------------------------------------------------------------------------
# Debug
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/v3/interfaces/{interface_id}/debug")
async def debug_v3_interface(
    project_id: int,
    interface_id: str,
    body: DebugRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet", "tester")),
):
    await _require_project(db, project_id)
    row = await _load_workspace(db, project_id, current_user, create=True)
    payload = copy.deepcopy(row.payload or {})
    env = await _resolve_env(db, project_id, body.env_id)
    iface = next((i for i in payload.get("interfaces", []) if str(i.get("id")) == str(interface_id)), None)
    if not iface:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="接口不存在")
    if iface.get("body_type") == "multipart" or (iface.get("transfer") or {}).get("profile"):
        from app.api.v1.records import access
        await access(project_id, current_user, db)
        env.http_project = project_id
        env.http_profiles = profiles(project_id, env.id)
    result = await debug_interface(iface, body.overrides or {}, env, body.data or {}, body.upstream)
    result = evidence_view(result)
    await db.refresh(row)
    payload = copy.deepcopy(row.payload or {})
    current = next((i for i in payload.get("interfaces", []) if str(i.get("id")) == str(interface_id)), None)
    if not current or _iface_behavior(current) != _iface_behavior(iface) or body.upstream or body.overrides:
        return ok({"result": result}, message="temporary debug")
    iface = current
    passed = result.get("status") == "passed"
    last_debug = {
        "status": "passed" if passed else "failed",
        "passed": passed,
        "at": _now_iso(),
        "source": "debug",
        "duration_ms": result.get("duration_ms", 0.0),
        "attempt_count": result.get("attempt_count", 1),
        "message": "单接口调试通过" if passed else "单接口调试失败",
    }
    iface["last_debug"] = last_debug
    iface["debug_status"] = "debugged" if passed else "needs_debug"
    iface["updated_at"] = _now_iso()
    # Update interface in payload
    payload["interfaces"] = [iface if str(i.get("id")) == str(interface_id) else i for i in payload.get("interfaces", [])]
    row.payload = payload
    await db.commit()
    await db.refresh(row)
    return ok({"result": result, "payload": row.payload}, message="debug finished")


# ---------------------------------------------------------------------------
# Run current orchestration
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/v3/cases/{case_id}/run")
async def run_v3_case(
    project_id: int,
    case_id: str,
    body: RunRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet", "tester")),
):
    await _require_project(db, project_id)
    row = await _load_workspace(db, project_id, current_user, create=True)
    payload = copy.deepcopy(row.payload or {})
    env = await _resolve_env(db, project_id, body.env_id)
    case = next((c for c in payload.get("cases", []) if str(c.get("id")) == str(case_id)), None)
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="测试用例不存在")
    if body.mode not in ("single", "batch"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="mode 仅支持 single 或 batch")
    case = copy.deepcopy(case)
    used = {n.get("interface_id") for n in case["orchestration"]["nodes"]}
    if any(i.get("id") in used and (i.get("body_type") == "multipart" or (i.get("transfer") or {}).get("profile"))
           for i in payload.get("interfaces", [])):
        from app.api.v1.records import access
        await access(project_id, current_user, db)
        env.http_project = project_id
        env.http_profiles = profiles(project_id, env.id)
    case["_inputs"] = body.inputs
    case["_catalogs"] = {}
    case["_journal"] = None
    if body.selection is not None:
        selected = set(body.selection)
        flow = case["orchestration"]
        flow["nodes"] = [n for n in flow["nodes"] if n["id"] in selected and not n.get("disabled")]
        if not selected or len(flow["nodes"]) != len(selected) or body.mode != "single":
            raise HTTPException(400, "请只选择启用的节点，并使用单行运行")
        if any(e["target"] in selected and e["source"] not in selected for e in flow["edges"]):
            raise HTTPException(400, "选区缺少上游，请补选依赖节点")
        flow["edges"] = [e for e in flow["edges"] if e["source"] in selected and e["target"] in selected]
    from app.api.v1.ui_actions import resolve_actions
    await resolve_actions(case,project_id,current_user,db,env)
    if any(((n.get("config") or {}).get("lookup") or {}).get("source","").startswith("db:")
           for n in case["orchestration"]["nodes"]):
        from app.api.v1.records import access
        from app.services.v3_lookup import catalogs
        await access(project_id, current_user, db)
        case["_catalogs"] = catalogs(project_id, env.name, current_user.username)
    from app.services.v3_journal import KINDS, active
    if any(n.get("part") in KINDS and not n.get("disabled") for n in case["orchestration"]["nodes"]):
        from app.api.v1.records import access, sources, LogSnapshot
        await access(project_id, current_user, db)
        case["_journal"] = dict(pid=project_id, env=env.name, sources=sources(project_id,env.name,current_user),
                                remaining=2*1024*1024, snapshots={})
    scope = body.scope if body.scope in ("all", "main") else "all"
    trace_id = f"v3-{uuid.uuid4().hex[:12]}"
    runtime_meta = {
        "trace_id": trace_id,
        "actor_id": current_user.id,
        "actor_name": current_user.username,
        "trigger": "manual",
        "env_name": env.name,
        "base_url": env.base_url,
        "mode": body.mode,
    }
    control = (project_id,current_user.id,body.journal_key)
    if body.journal_key and case["_journal"]:
        if control in active:
            raise HTTPException(409,"运行已存在")
        active[control] = case["_journal"]
    capture_logs = bool(body.capture_logs)
    try:
        result = await run_orchestration(
            case,
            payload.get("interfaces", []),
            env,
            mode=body.mode,
            row_id=body.row_id,
            first_row_trial=bool(body.first_row_trial),
            scope=scope,
            capture_logs=capture_logs,
            runtime_meta=runtime_meta,
            scenes=validate_assets(payload),
        )
    except V3PreflightError as exc:
        detail = exc.message if not exc.details else exc.message + "：" + "；".join(exc.details)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"运行失败：{exc}") from exc

    finally:
        if body.journal_key and case["_journal"]:
            active.pop(control,None)

    if body.selection is not None:
        return ok({"summary": result["summary"], "rows": [
            [{k: n.get(k) for k in ("alias", "status", "reason", "extracted_vars")} for n in r["node_results"]]
            for r in result["row_results"]]})
    journal_ctx = case["_journal"]
    case = next(c for c in payload["cases"] if str(c["id"]) == str(case_id))
    execution_logs = result.get("execution_logs") or []
    run_meta = result.get("run_meta") if isinstance(result.get("run_meta"), dict) else {}
    if not run_meta:
        # Defensive fallback for a legacy/mocked engine result: keep trace/actor/env information.
        fallback_ts = _now_iso()
        run_meta = {**runtime_meta, "started_at": fallback_ts, "finished_at": fallback_ts, "capture_logs": capture_logs}
    failure_analysis = result.get("failure_analysis")
    if not isinstance(failure_analysis, dict):
        try:
            failure_analysis = analyze_run_failures(result.get("row_results") or [], execution_logs=execution_logs)
        except Exception:
            failure_analysis = {"overall": None, "failures": [], "counts": {}}
    # V3.1 observability lives in the existing summary JSON (no schema/table change).
    summary = {
        **result["summary"],
        "execution_logs": execution_logs,
        "failure_analysis": failure_analysis,
        "run_meta": run_meta,
    }

    started = _now()
    old_status = str(case.get("status") or "not_started")
    old_needs = bool(case.get("needs_retest"))
    overall = result["status"]
    passed_rows = result["summary"]["passed_rows"]
    total_rows = result["summary"]["total_rows"]
    if overall == "passed":
        new_status = "auto_passed"
        sublabel = "单数据通过" if body.mode == "single" else f"数据驱动通过（{passed_rows} 行）"
    else:
        new_status = "failed"
        sublabel = None

    run = V3Run(
        project_id=project_id,
        case_id=case_id,
        case_title=str(case.get("title") or ""),
        trigger_type="manual",
        mode=body.mode,
        env_name=env.name,
        base_url=env.base_url,
        status=overall,
        total_rows=total_rows,
        passed_rows=passed_rows,
        failed_rows=result["summary"]["failed_rows"],
        duration_ms=result["duration_ms"],
        summary=summary,
        results=result["row_results"],
        dataset_snapshot=result["dataset_snapshot"],
        write_back=body.write_back,
        first_row_trial=result["first_row_trial"],
        actor_id=current_user.id,
        actor_name=current_user.username,
        started_at=started,
        finished_at=_now(),
        created_at=started,
    )
    db.add(run)
    await db.flush()

    if journal_ctx:
        for uid, info in journal_ctx["snapshots"].items():
            db.add(LogSnapshot(id=uid,project=project_id,run_id=run.id,info=info))

    # Simulated runs remain available as evidence, never as real completion events.
    if run_meta.get("mock_scenes"):
        case["last_mock"] = {"run_id": run.id, "status": overall, "at": started.isoformat(),
                             "scenes": run_meta["mock_scenes"]}
        row.payload = payload
        await db.commit()
        await db.refresh(run)
        return ok({"run": _serialize_run(run), "payload": payload, "case": case}, message="simulation finished")

    # Case state update
    case["conclusion_source"] = "自动"
    case["conclusion_time"] = _now_iso()
    old_needs_final = old_needs
    case["status"] = new_status
    case["pass_sublabel"] = sublabel
    case["needs_retest"] = False
    case["needs_retest_reason"] = ""
    case["updated_at"] = _now_iso()
    case["last_run_id"] = run.id
    case["last_run_at"] = run.started_at.isoformat()
    case["last_run_mode"] = body.mode
    case["last_run_status"] = overall

    # Append event only when state/retest actually changed (prevents double counting re-runs)
    if new_status != old_status or old_needs:
        attempted_rows = total_rows
        note = f"{'单数据' if body.mode == 'single' else '批量数据'}运行{'通过' if overall == 'passed' else '失败'}（{passed_rows}/{attempted_rows} 行）"
        if result["summary"].get("stop_trial_failed"):
            note += "；首行试跑失败，已停止执行其余行"
        if body.mode == "batch":
            note = ("先试跑第 1 行，通过后继续其余行；" if result["first_row_trial"] else "") + note
        _append_event(db, project_id, case_id, old_status, new_status, False, "auto", current_user, note, run_id=run.id)

    # Reverse light-up: interfaces executed and passed during this run are marked debugged
    passed_ifaces = set(result.get("passed_interfaces") or [])
    if passed_ifaces:
        now_iso = _now_iso()
        updated_ifaces = []
        for iface in payload.get("interfaces", []):
            if str(iface.get("id")) in passed_ifaces:
                iface["debug_status"] = "debugged"
                iface["last_debug"] = {
                    "status": "passed",
                    "passed": True,
                    "at": now_iso,
                    "source": "flow",
                    "duration_ms": result["duration_ms"],
                    "message": "流程运行中执行通过，已反向点亮为已调试",
                }
                iface["updated_at"] = now_iso
                updated_ifaces.append(iface.get("op_name") or iface.get("id"))
        payload["interfaces"] = payload.get("interfaces", [])
        run.summary = {**run.summary, "reverse_lit_interfaces": updated_ifaces}

    row.payload = payload
    await db.commit()
    await db.refresh(run)
    await db.refresh(row)
    return ok({"run": _serialize_run(run), "payload": row.payload, "case": case}, message="run finished")


# ---------------------------------------------------------------------------
# Manual mark
# ---------------------------------------------------------------------------


@router.post("/projects/{project_id}/v3/cases/{case_id}/mark")
async def mark_v3_case(
    project_id: int,
    case_id: str,
    body: MarkRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet", "tester")),
):
    await _require_project(db, project_id)
    if body.mark not in ("passed", "failed", "blocked"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="mark 仅支持 passed / failed / blocked")
    if body.mark == "blocked" and not (body.note or "").strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="人工阻塞必须填写阻塞原因")
    row = await _load_workspace(db, project_id, current_user, create=True)
    payload = copy.deepcopy(row.payload or {})
    case = next((c for c in payload.get("cases", []) if str(c.get("id")) == str(case_id)), None)
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="测试用例不存在")
    old_status = str(case.get("status") or "not_started")
    old_needs = bool(case.get("needs_retest"))
    if body.mark == "passed":
        new_status, sublabel = "manual_passed", "人工通过"
    elif body.mark == "failed":
        new_status, sublabel = "failed", None
    else:
        new_status, sublabel = "blocked", None
    case["status"] = new_status
    case["pass_sublabel"] = sublabel
    case["needs_retest"] = False
    case["needs_retest_reason"] = ""
    case["updated_at"] = _now_iso()
    case["conclusion_source"] = "手工"
    case["conclusion_time"] = _now_iso()
    note = (body.note or "").strip() or {"passed": "人工确认通过", "failed": "人工标记失败", "blocked": "人工标记阻塞"}[body.mark]
    _append_event(db, project_id, case_id, old_status, new_status, False, "manual", current_user, note)
    row.payload = payload
    await db.commit()
    await db.refresh(row)
    return ok({"case": case, "payload": row.payload}, message="marked")


# ---------------------------------------------------------------------------
# Runs / report / db preview
# ---------------------------------------------------------------------------


@router.get("/projects/{project_id}/v3/http-profiles")
async def list_http_profiles(project_id: int, env_id: int, db: AsyncSession = Depends(get_db),
                             user: User = Depends(require_roles("admin", "sdet", "tester"))):
    from app.api.v1.records import access
    await access(project_id, user, db)
    env = await _resolve_env(db, project_id, env_id)
    return ok([dict(name=name, oauth=bool(item.get("token_url")), mtls=bool(item.get("cert_file")))
               for name, item in profiles(project_id, env.id).items() if isinstance(item, dict)])


@router.get("/projects/{project_id}/v3/cases/{case_id}/runs")
async def list_v3_case_runs(
    project_id: int,
    case_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    await _require_project(db, project_id)
    rows = (
        await db.execute(
            select(V3Run)
            .where(V3Run.project_id == project_id, V3Run.case_id == case_id)
            .order_by(V3Run.id.desc())
            .limit(limit)
        )
    ).scalars().all()
    return ok({"runs": [_serialize_run(r, include_results=False) for r in rows], "total": len(rows)})


@router.get("/projects/{project_id}/v3/runs/{run_id}")
async def get_v3_run(
    project_id: int,
    run_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    run = (await db.execute(select(V3Run).where(V3Run.id == run_id, V3Run.project_id == project_id))).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="运行记录不存在")
    return ok({"run": _serialize_run(run, include_results=True)})


@router.get("/projects/{project_id}/v3/runs/{run_id}/export")
async def export_v3_run(
    project_id: int,
    run_id: int,
    format: str = Query(default="json", pattern="^(json|junit)$"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Export a frozen, redacted V4.2 run snapshot for CI and defect systems.

    The export is derived from the persisted V3Run only. It never re-runs the
    case and it does not read the current workspace, so later edits cannot
    change historical evidence.
    """
    run = (await db.execute(select(V3Run).where(V3Run.id == run_id, V3Run.project_id == project_id))).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="运行记录不存在")
    snapshot = _serialize_run(run, include_results=True)
    snapshot["snapshot_format"] = "qa-v4.2"
    snapshot["immutable"] = True
    canonical = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    snapshot["snapshot_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    filename_base = f"qa-run-{run.id}"
    if format == "json":
        content = json.dumps(snapshot, ensure_ascii=False, indent=2, default=str)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.json"'},
        )

    results = snapshot.get("results") or []
    suite = ET.Element("testsuite", {
        "name": str(run.case_title or run.case_id),
        "tests": str(sum(len(r.get("node_results") or []) for r in results)),
        "failures": str(sum(1 for r in results for n in (r.get("node_results") or []) if n.get("status") == "failed")),
        "skipped": str(sum(1 for r in results for n in (r.get("node_results") or []) if n.get("status") == "skipped")),
        "time": f"{float(run.duration_ms or 0) / 1000:.3f}",
    })
    props = ET.SubElement(suite, "properties")
    for key, value in {
        "run_id": run.id,
        "case_id": run.case_id,
        "status": run.status,
        "trace_id": (snapshot.get("run_meta") or {}).get("trace_id", ""),
        "snapshot_sha256": snapshot["snapshot_sha256"],
    }.items():
        ET.SubElement(props, "property", {"name": str(key), "value": str(value)})
    for row in results:
        for node in row.get("node_results") or []:
            testcase = ET.SubElement(suite, "testcase", {
                "classname": str(run.case_id),
                "name": f"row-{row.get('row_index')}/{node.get('alias') or node.get('node_id')}",
                "time": f"{float(node.get('duration_ms') or 0) / 1000:.3f}",
            })
            if node.get("status") == "failed":
                failure = ET.SubElement(testcase, "failure", {"message": str(node.get("reason") or node.get("error") or "节点失败")})
                failure.text = json.dumps(node.get("assertions") or [], ensure_ascii=False, default=str)
            elif node.get("status") == "skipped":
                ET.SubElement(testcase, "skipped", {"message": str(node.get("reason") or "上游节点跳过")})
    xml = ET.tostring(suite, encoding="utf-8", xml_declaration=True)
    return Response(
        content=xml,
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="{filename_base}.xml"'},
    )


@router.get("/projects/{project_id}/v3/report")
async def get_v3_report(
    project_id: int,
    date: Optional[str] = Query(default=None),
    module_id: Optional[str] = Query(default=None),
    tester: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _require_project(db, project_id)
    row = await _load_workspace(db, project_id, current_user, create=True)
    payload = row.payload or {}
    events = (await db.execute(select(V3CaseEvent).where(V3CaseEvent.project_id == project_id).order_by(V3CaseEvent.id.asc()))).scalars().all()
    try:
        report = build_daily_report(
            cases=payload.get("cases", []),
            modules=payload.get("modules", []),
            events=[_serialize_event(e) for e in events],
            selected_date=date,
            module_id=module_id or None,
            tester=tester or None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    from app.models.entities import WorkspaceCatalog
    catalog = (await db.execute(select(WorkspaceCatalog).where(WorkspaceCatalog.project_id == project_id))).scalar_one_or_none()
    codes = {}
    if catalog and isinstance(catalog.payload, dict) and report["date"] == report["today"]:
        for bug in catalog.payload.get("defects") or []:
            evidence = bug.get("evidence") if isinstance(bug, dict) else None
            if isinstance(evidence, dict) and evidence.get("v3CaseId") and bug.get("bugCode"):
                codes.setdefault(str(evidence["v3CaseId"]), []).append(str(bug["bugCode"])[:80])
            if isinstance(bug,dict) and bug.get("bugCode"):
                for i in bug.get("impacts") or []:
                    if isinstance(i,dict) and i.get("cid"):
                        values=codes.setdefault(str(i["cid"]),[])
                        if bug["bugCode"] not in values:
                            values.append(str(bug["bugCode"])[:80])
    for item in report["cases"]:
        item["bugs"] = codes.get(item["id"], [])
    report["simulations"] = [
        {"case_id": c["id"], "title": c["title"], **c["last_mock"]}
        for c in payload.get("cases", []) if c.get("last_mock")
    ]
    return ok(report)


@router.post("/projects/{project_id}/v3/db/preview")
async def preview_v3_db(
    project_id: int,
    body: DbPreviewRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    await _require_project(db, project_id)
    try:
        result = await execute_readonly_sql(body.sql, limit=max(1, min(body.limit, 500)))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return ok(result)
