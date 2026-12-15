from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.core.url_guard import validate_outbound_url
from app.models.entities import Environment, Project, ScheduledTask, TestSuite, User
from app.schemas.schemas import (
    ScheduledTaskCreate,
    ScheduledTaskUpdate,
    WebhookTestRequest,
)
from app.services.notifier import send_webhook_sync
from app.services.scheduler_service import (
    remove_task_job,
    run_scheduled_task_by_id,
    sync_task_job,
    validate_cron,
)

router = APIRouter(tags=["Scheduled Tasks & Alerts"])


def _serialize_task(t: ScheduledTask) -> dict:
    return {
        "id": t.id,
        "project_id": t.project_id,
        "suite_id": t.suite_id,
        "env_id": t.env_id,
        "name": t.name,
        "cron_expr": t.cron_expr,
        "is_enabled": t.is_enabled,
        "retry_count": t.retry_count,
        "webhook_type": t.webhook_type,
        "webhook_url": t.webhook_url,
        "notify_on": t.notify_on,
        "last_run_at": t.last_run_at.isoformat() if t.last_run_at else None,
        "last_status": t.last_status,
        "created_at": t.created_at.isoformat(),
    }


@router.get("/projects/{project_id}/schedules")
async def list_schedules(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(
            select(ScheduledTask).where(ScheduledTask.project_id == project_id).order_by(ScheduledTask.id.desc())
        )
    ).scalars().all()
    return ok([_serialize_task(t) for t in rows])


@router.post("/projects/{project_id}/schedules")
async def create_schedule(
    project_id: int,
    payload: ScheduledTaskCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    suite = (
        await db.execute(select(TestSuite).where(TestSuite.id == payload.suite_id, TestSuite.project_id == project_id))
    ).scalar_one_or_none()
    if not suite:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Suite does not belong to this project")

    env = (
        await db.execute(select(Environment).where(Environment.id == payload.env_id, Environment.project_id == project_id))
    ).scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Environment does not belong to this project")

    try:
        validate_cron(payload.cron_expr)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid 5-field cron expression: {exc}",
        ) from exc

    task = ScheduledTask(
        project_id=project_id,
        suite_id=payload.suite_id,
        env_id=payload.env_id,
        name=payload.name,
        cron_expr=payload.cron_expr.strip(),
        is_enabled=payload.is_enabled,
        retry_count=payload.retry_count,
        webhook_type=payload.webhook_type,
        webhook_url=payload.webhook_url.strip(),
        notify_on=payload.notify_on,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    sync_task_job(task)
    return ok(_serialize_task(task), message="created")


@router.put("/schedules/{task_id}")
async def update_schedule(
    task_id: int,
    payload: ScheduledTaskUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    task = (await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled task not found")

    if payload.cron_expr is not None:
        try:
            validate_cron(payload.cron_expr)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid 5-field cron expression: {exc}",
            ) from exc

    for field in (
        "name",
        "suite_id",
        "env_id",
        "cron_expr",
        "is_enabled",
        "retry_count",
        "webhook_type",
        "webhook_url",
        "notify_on",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(task, field, val.strip() if isinstance(val, str) else val)

    await db.commit()
    await db.refresh(task)
    sync_task_job(task)
    return ok(_serialize_task(task), message="updated")


@router.patch("/schedules/{task_id}/toggle")
async def toggle_schedule(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    task = (await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled task not found")

    task.is_enabled = not task.is_enabled
    await db.commit()
    await db.refresh(task)
    sync_task_job(task)
    return ok(_serialize_task(task), message="toggled")


@router.delete("/schedules/{task_id}")
async def delete_schedule(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    task = (await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled task not found")
    remove_task_job(task_id)
    await db.delete(task)
    await db.commit()
    return ok({"deleted_id": task_id}, message="deleted")


@router.post("/schedules/{task_id}/trigger")
async def trigger_schedule_now(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    task = (await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))).scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled task not found")

    report_id = await run_scheduled_task_by_id(task_id, trigger_type="schedule_manual")
    if report_id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Scheduled task execution failed; check server logs for details",
        )
    return ok({"task_id": task_id, "report_id": report_id}, message="triggered")


@router.post("/schedules/test-webhook")
async def test_webhook(
    payload: WebhookTestRequest,
    _: User = Depends(require_roles("admin", "sdet")),
):
    validate_outbound_url(payload.webhook_url.strip())
    success, detail = await run_in_threadpool(
        send_webhook_sync,
        payload.webhook_type,
        payload.webhook_url.strip(),
        "[QA-xx-Platform] Webhook 连通性测试",
        "- 状态：测试消息发送成功\n- 来源：定时巡检与告警配置",
        {"test": True},
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Webhook test failed: {detail}")
    return ok({"delivered": True, "detail": detail})
