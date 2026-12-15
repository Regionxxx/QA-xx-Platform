from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.core.url_guard import validate_outbound_url
from app.models.entities import PerfReport, PerfTask, Project, User
from app.schemas.schemas import PerfTaskCreate
from engine.perf_runner import generate_locustfile, run_load_test

router = APIRouter(tags=["Performance Testing"])


def _serialize_task(t: PerfTask) -> dict:
    return {
        "id": t.id,
        "project_id": t.project_id,
        "name": t.name,
        "method": t.method,
        "target_url": t.target_url,
        "headers": t.headers,
        "body": t.body,
        "users": t.users,
        "duration_seconds": t.duration_seconds,
        "spawn_rate": t.spawn_rate,
        "created_at": t.created_at.isoformat(),
    }


def _serialize_report(r: PerfReport) -> dict:
    return {
        "id": r.id,
        "project_id": r.project_id,
        "task_id": r.task_id,
        "task_name": r.task_name,
        "status": r.status,
        "users": r.users,
        "duration_seconds": r.duration_seconds,
        "total_requests": r.total_requests,
        "error_count": r.error_count,
        "error_rate": r.error_rate,
        "rps": r.rps,
        "avg_rt_ms": r.avg_rt_ms,
        "p95_rt_ms": r.p95_rt_ms,
        "p99_rt_ms": r.p99_rt_ms,
        "timeline": r.timeline,
        "created_at": r.created_at.isoformat(),
    }


@router.get("/projects/{project_id}/perf-tasks")
async def list_perf_tasks(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(PerfTask).where(PerfTask.project_id == project_id).order_by(PerfTask.id.desc()))
    ).scalars().all()
    return ok([_serialize_task(t) for t in rows])


@router.post("/projects/{project_id}/perf-tasks")
async def create_perf_task(
    project_id: int,
    payload: PerfTaskCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    validate_outbound_url(payload.target_url.strip())

    task = PerfTask(
        project_id=project_id,
        name=payload.name,
        method=payload.method.upper(),
        target_url=payload.target_url.strip(),
        headers=payload.headers,
        body=payload.body,
        users=payload.users,
        duration_seconds=payload.duration_seconds,
        spawn_rate=payload.spawn_rate,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return ok(_serialize_task(task), message="created")


@router.delete("/perf-tasks/{task_id}")
async def delete_perf_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    task = (await db.execute(select(PerfTask).where(PerfTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Performance task not found")
    await db.delete(task)
    await db.commit()
    return ok({"deleted_id": task_id}, message="deleted")


@router.post("/perf-tasks/{task_id}/run")
async def run_perf_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    task = (await db.execute(select(PerfTask).where(PerfTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Performance task not found")

    result = await run_in_threadpool(
        run_load_test,
        task.target_url,
        task.method,
        task.headers or {},
        task.body,
        task.users,
        task.duration_seconds,
        task.spawn_rate,
    )

    report = PerfReport(
        project_id=task.project_id,
        task_id=task.id,
        task_name=task.name,
        status=result["status"],
        users=result["users"],
        duration_seconds=result["duration_seconds"],
        total_requests=result["total_requests"],
        error_count=result["error_count"],
        error_rate=result["error_rate"],
        rps=result["rps"],
        avg_rt_ms=result["avg_rt_ms"],
        p95_rt_ms=result["p95_rt_ms"],
        p99_rt_ms=result["p99_rt_ms"],
        timeline=result["timeline"],
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return ok(_serialize_report(report))


@router.get("/perf-tasks/{task_id}/locustfile")
async def export_locustfile(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    task = (await db.execute(select(PerfTask).where(PerfTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Performance task not found")

    script = generate_locustfile(
        name=task.name,
        method=task.method,
        target_url=task.target_url,
        headers=task.headers,
        body=task.body,
    )
    return ok({"filename": f"locustfile_task_{task.id}.py", "content": script})


@router.get("/projects/{project_id}/perf-reports")
async def list_perf_reports(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(PerfReport).where(PerfReport.project_id == project_id).order_by(PerfReport.id.desc()))
    ).scalars().all()
    return ok([_serialize_report(r) for r in rows])
