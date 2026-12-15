from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import TestReport, User
from app.schemas.schemas import ExecutionRunRequest
from app.services.execution_service import execute_suite_or_cases, serialize_report

router = APIRouter(tags=["Executions & Reports"])


@router.post("/executions/run")
async def run_execution(
    payload: ExecutionRunRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    saved = await execute_suite_or_cases(
        db=db,
        project_id=payload.project_id,
        env_id=payload.env_id,
        suite_id=payload.suite_id,
        case_ids=payload.case_ids,
        variables=payload.variables,
        trigger_type=payload.trigger_type,
        use_pytest=payload.use_pytest,
        retry_count=payload.retry_count,
    )
    return ok(serialize_report(saved, include_details=True))


@router.get("/projects/{project_id}/reports")
async def list_reports(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(TestReport).where(TestReport.project_id == project_id).order_by(TestReport.id.desc()))
    ).scalars().all()
    return ok([serialize_report(r) for r in rows])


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
    return ok(serialize_report(report, include_details=True))
