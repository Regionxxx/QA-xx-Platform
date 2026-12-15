from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user
from app.models.entities import (
    ApiCase,
    PerfTask,
    Project,
    ScheduledTask,
    TestReport,
    TestSuite,
    UiCase,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
async def get_summary(
    project_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project_count = (await db.execute(select(func.count(Project.id)))).scalar() or 0

    case_q = select(func.count(ApiCase.id))
    ui_case_q = select(func.count(UiCase.id))
    perf_task_q = select(func.count(PerfTask.id))
    suite_q = select(func.count(TestSuite.id))
    report_count_q = select(func.count(TestReport.id))
    sched_q = select(func.count(ScheduledTask.id)).where(ScheduledTask.is_enabled.is_(True))
    recent_q = select(TestReport)

    if project_id is not None:
        case_q = case_q.where(ApiCase.project_id == project_id)
        ui_case_q = ui_case_q.where(UiCase.project_id == project_id)
        perf_task_q = perf_task_q.where(PerfTask.project_id == project_id)
        suite_q = suite_q.where(TestSuite.project_id == project_id)
        report_count_q = report_count_q.where(TestReport.project_id == project_id)
        sched_q = sched_q.where(ScheduledTask.project_id == project_id)
        recent_q = recent_q.where(TestReport.project_id == project_id)

    case_count = (await db.execute(case_q)).scalar() or 0
    ui_case_count = (await db.execute(ui_case_q)).scalar() or 0
    perf_task_count = (await db.execute(perf_task_q)).scalar() or 0
    suite_count = (await db.execute(suite_q)).scalar() or 0
    report_count = (await db.execute(report_count_q)).scalar() or 0
    active_schedule_count = (await db.execute(sched_q)).scalar() or 0

    recent_rows = (
        await db.execute(recent_q.order_by(TestReport.id.desc()).limit(14))
    ).scalars().all()

    total_cases_run = sum(r.total for r in recent_rows)
    total_passed = sum(r.passed for r in recent_rows)
    pass_rate = round((total_passed / total_cases_run) * 100, 2) if total_cases_run else 0.0

    trend = [
        {
            "report_id": r.id,
            "label": f"#{r.id}",
            "pass_rate": round((r.passed / r.total) * 100, 2) if r.total else 0.0,
            "duration_ms": r.duration_ms,
            "passed": r.passed,
            "failed": r.failed,
            "status": r.status,
            "trigger_type": r.trigger_type,
        }
        for r in reversed(recent_rows)
    ]

    return ok(
        {
            "scope_project_id": project_id,
            "project_count": project_count,
            "case_count": case_count,
            "ui_case_count": ui_case_count,
            "perf_task_count": perf_task_count,
            "suite_count": suite_count,
            "report_count": report_count,
            "active_schedule_count": active_schedule_count,
            "recent_pass_rate": pass_rate,
            "trend": trend,
            "recent_reports": [
                {
                    "id": r.id,
                    "project_id": r.project_id,
                    "suite_id": r.suite_id,
                    "trigger_type": r.trigger_type,
                    "status": r.status,
                    "total": r.total,
                    "passed": r.passed,
                    "failed": r.failed,
                    "duration_ms": r.duration_ms,
                    "created_at": r.created_at.isoformat(),
                }
                for r in recent_rows[:10]
            ],
        }
    )
