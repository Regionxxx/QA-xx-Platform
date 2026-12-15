from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user
from app.models.entities import (
    ApiCase,
    Environment,
    TestReport,
    TestReportDetail,
    TestSuite,
    User,
)
from app.schemas.schemas import ExecutionRunRequest
from engine.api_runner import run_plan

router = APIRouter(tags=["Executions & Reports"])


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
    }


def _serialize_report(r: TestReport, include_details: bool = False) -> dict:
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


@router.post("/executions/run")
async def run_execution(
    payload: ExecutionRunRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    env = (await db.execute(select(Environment).where(Environment.id == payload.env_id))).scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    merged_vars: Dict[str, Any] = dict(env.variables or {})
    ordered_case_ids: List[int] = list(payload.case_ids)

    if payload.suite_id is not None:
        stmt = (
            select(TestSuite)
            .options(selectinload(TestSuite.suite_cases))
            .where(TestSuite.id == payload.suite_id)
        )
        suite = (await db.execute(stmt)).scalar_one_or_none()
        if not suite:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
        merged_vars.update(suite.variables or {})
        ordered_case_ids = [sc.case_id for sc in sorted(suite.suite_cases, key=lambda x: x.sort_order)]

    merged_vars.update(payload.variables or {})

    if not ordered_case_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No test cases specified")

    rows = (await db.execute(select(ApiCase).where(ApiCase.id.in_(ordered_case_ids)))).scalars().all()
    case_map = {c.id: c for c in rows}
    ordered_cases = [case_map[cid] for cid in ordered_case_ids if cid in case_map]

    if not ordered_cases:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Specified API cases not found")

    report = TestReport(
        project_id=payload.project_id,
        suite_id=payload.suite_id,
        env_id=payload.env_id,
        trigger_type=payload.trigger_type,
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

    use_pytest = settings.USE_PYTEST_RUNNER if payload.use_pytest is None else payload.use_pytest
    result = await run_in_threadpool(run_plan, plan, use_pytest)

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
                request_snapshot=item.get("request_snapshot") or {},
                response_status=item.get("response_status") or 0,
                response_snapshot=item.get("response_snapshot") or {},
                assertion_results=item.get("assertion_results") or [],
                extracted_vars=item.get("extracted_vars") or {},
                duration_ms=item.get("duration_ms") or 0.0,
                error_message=item.get("error_message"),
            )
        )

    await db.commit()
    stmt = select(TestReport).options(selectinload(TestReport.details)).where(TestReport.id == report.id)
    saved = (await db.execute(stmt)).scalar_one()
    return ok(_serialize_report(saved, include_details=True))


@router.get("/projects/{project_id}/reports")
async def list_reports(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(TestReport).where(TestReport.project_id == project_id).order_by(TestReport.id.desc()))
    ).scalars().all()
    return ok([_serialize_report(r) for r in rows])


@router.get("/reports/{report_id}")
async def get_report(
    report_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(TestReport).options(selectinload(TestReport.details)).where(TestReport.id == report_id)
    report = (await db.execute(stmt)).scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return ok(_serialize_report(report, include_details=True))
