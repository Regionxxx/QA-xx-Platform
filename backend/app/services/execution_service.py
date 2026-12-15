from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.models.entities import (
    ApiCase,
    Environment,
    TestReport,
    TestReportDetail,
    TestSuite,
)
from app.services.notifier import send_webhook_sync
from engine.api_runner import run_plan


_SENSITIVE_HEADER_KEYS = {"authorization", "cookie", "set-cookie", "x-api-key", "proxy-authorization"}


def _redact_snapshot(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(snapshot, dict):
        return snapshot
    cloned = dict(snapshot)
    hdrs = cloned.get("headers")
    if isinstance(hdrs, dict):
        cloned["headers"] = {
            k: ("******" if str(k).lower() in _SENSITIVE_HEADER_KEYS else v)
            for k, v in hdrs.items()
        }
    return cloned


def _case_to_spec(c: ApiCase) -> Dict[str, Any]:
    return {
        "id": c.id,
        "name": c.name,
        "method": c.method,
        "path": c.path,
        "headers": c.headers or {},
        "params": c.params or {},
        "body": c.body,
        "extractors": c.extractors or [],
        "assertions": c.assertions or [],
        "dataset": c.dataset or [],
    }


def serialize_report(r: TestReport, include_details: bool = False) -> dict:
    data = {
        "id": r.id,
        "project_id": r.project_id,
        "suite_id": r.suite_id,
        "env_id": r.env_id,
        "trigger_type": r.trigger_type,
        "status": r.status,
        "total": r.total,
        "passed": r.passed,
        "failed": r.failed,
        "pass_rate": round((r.passed / r.total) * 100, 2) if r.total else 0.0,
        "duration_ms": r.duration_ms,
        "created_at": r.created_at.isoformat(),
    }
    if include_details:
        data["details"] = [
            {
                "id": d.id,
                "case_id": d.case_id,
                "case_name": d.case_name,
                "status": d.status,
                "request_url": d.request_url,
                "request_method": d.request_method,
                "request_snapshot": d.request_snapshot,
                "response_status": d.response_status,
                "response_snapshot": d.response_snapshot,
                "assertion_results": d.assertion_results,
                "extracted_vars": d.extracted_vars,
                "duration_ms": d.duration_ms,
                "error_message": d.error_message,
            }
            for d in r.details
        ]
    return data


async def execute_suite_or_cases(
    db: AsyncSession,
    project_id: int,
    env_id: int,
    suite_id: Optional[int] = None,
    case_ids: Optional[List[int]] = None,
    variables: Optional[Dict[str, Any]] = None,
    trigger_type: str = "manual",
    use_pytest: Optional[bool] = None,
    retry_count: int = 0,
    webhook_type: str = "none",
    webhook_url: str = "",
    notify_on: str = "on_failure",
    task_name: str = "",
) -> TestReport:
    env = (await db.execute(select(Environment).where(Environment.id == env_id))).scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    if env.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Environment does not belong to the specified project",
        )

    merged_vars: Dict[str, Any] = dict(env.variables or {})
    ordered_case_ids: List[int] = list(case_ids or [])
    suite_name = task_name

    if suite_id is not None:
        stmt = (
            select(TestSuite)
            .options(selectinload(TestSuite.suite_cases))
            .where(TestSuite.id == suite_id)
        )
        suite = (await db.execute(stmt)).scalar_one_or_none()
        if not suite:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
        if suite.project_id != project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Test suite does not belong to the specified project",
            )
        merged_vars.update(suite.variables or {})
        ordered_case_ids = [sc.case_id for sc in sorted(suite.suite_cases, key=lambda x: x.sort_order)]
        suite_name = suite_name or suite.name

    merged_vars.update(variables or {})

    if not ordered_case_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No test cases specified")

    rows = (
        await db.execute(
            select(ApiCase).where(ApiCase.project_id == project_id, ApiCase.id.in_(ordered_case_ids))
        )
    ).scalars().all()
    case_map = {c.id: c for c in rows}
    ordered_cases = [case_map[cid] for cid in ordered_case_ids if cid in case_map]

    if not ordered_cases:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Specified API cases not found")

    report = TestReport(
        project_id=project_id,
        suite_id=suite_id,
        env_id=env_id,
        trigger_type=trigger_type,
        status="running",
        total=len(ordered_cases),
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)

    plan = {
        "base_url": env.base_url,
        "headers": env.headers or {},
        "variables": merged_vars,
        "cases": [_case_to_spec(c) for c in ordered_cases],
    }

    run_with_pytest = settings.USE_PYTEST_RUNNER if use_pytest is None else use_pytest
    attempts = max(0, min(retry_count, 3)) + 1
    result: Dict[str, Any] = {}
    for _ in range(attempts):
        result = await run_in_threadpool(run_plan, plan, run_with_pytest)
        if result.get("status") == "passed":
            break

    report.status = result["status"]
    report.total = result["total"]
    report.passed = result["passed"]
    report.failed = result["failed"]
    report.duration_ms = result["duration_ms"]

    for item in result.get("details") or []:
        db.add(
            TestReportDetail(
                report_id=report.id,
                case_id=item.get("case_id"),
                case_name=item.get("case_name") or "",
                status=item.get("status") or "failed",
                request_url=item.get("request_url") or "",
                request_method=item.get("request_method") or "GET",
                request_snapshot=_redact_snapshot(item.get("request_snapshot") or {}),
                response_status=item.get("response_status") or 0,
                response_snapshot=_redact_snapshot(item.get("response_snapshot") or {}),
                assertion_results=item.get("assertion_results") or [],
                extracted_vars=item.get("extracted_vars") or {},
                duration_ms=item.get("duration_ms") or 0.0,
                error_message=item.get("error_message"),
            )
        )

    await db.commit()
    stmt = select(TestReport).options(selectinload(TestReport.details)).where(TestReport.id == report.id)
    saved = (await db.execute(stmt)).scalar_one()

    should_notify = (
        webhook_type != "none"
        and bool(webhook_url)
        and (notify_on == "always" or (notify_on == "on_failure" and saved.status != "passed"))
    )
    if should_notify:
        pass_rate = round((saved.passed / saved.total) * 100, 2) if saved.total else 0.0
        title = f"[QA-xx-Platform] {suite_name or '自动化回归'} {'通过' if saved.status == 'passed' else '告警失败'}"
        summary_text = (
            f"- 环境：{env.name} ({env.base_url})\n"
            f"- 触发方式：{trigger_type}\n"
            f"- 执行结果：{saved.passed}/{saved.total} 通过（通过率 {pass_rate}%）\n"
            f"- 总耗时：{saved.duration_ms} ms\n"
            f"- 报告 ID：#{saved.id}"
        )
        await run_in_threadpool(
            send_webhook_sync,
            webhook_type,
            webhook_url,
            title,
            summary_text,
            serialize_report(saved),
        )

    return saved
