from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.entities import ScheduledTask
from app.services.execution_service import execute_suite_or_cases

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


def _job_id(task_id: int) -> str:
    return f"qa_schedule_{task_id}"


def validate_cron(cron_expr: str) -> CronTrigger:
    return CronTrigger.from_crontab(cron_expr.strip())


async def run_scheduled_task_by_id(task_id: int, trigger_type: str = "cron") -> Optional[int]:
    async with AsyncSessionLocal() as db:
        task = (await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))).scalar_one_or_none()
        if not task:
            return None
        try:
            report = await execute_suite_or_cases(
                db=db,
                project_id=task.project_id,
                env_id=task.env_id,
                suite_id=task.suite_id,
                trigger_type=trigger_type,
                retry_count=task.retry_count,
                webhook_type=task.webhook_type,
                webhook_url=task.webhook_url,
                notify_on=task.notify_on,
                task_name=task.name,
            )
            task.last_run_at = datetime.now(timezone.utc)
            task.last_status = report.status
            await db.commit()
            return report.id
        except Exception:
            logger.exception("Scheduled task %s failed during execution", task_id)
            task.last_run_at = datetime.now(timezone.utc)
            task.last_status = "error"
            await db.commit()
            return None


def sync_task_job(task: ScheduledTask) -> None:
    jid = _job_id(task.id)
    if scheduler.get_job(jid):
        scheduler.remove_job(jid)
    if task.is_enabled:
        trigger = validate_cron(task.cron_expr)
        scheduler.add_job(
            run_scheduled_task_by_id,
            trigger=trigger,
            id=jid,
            args=[task.id, "cron"],
            replace_existing=True,
            max_instances=1,
        )


def remove_task_job(task_id: int) -> None:
    jid = _job_id(task_id)
    if scheduler.get_job(jid):
        scheduler.remove_job(jid)


async def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.start()
    async with AsyncSessionLocal() as db:
        tasks = (await db.execute(select(ScheduledTask).where(ScheduledTask.is_enabled.is_(True)))).scalars().all()
        for t in tasks:
            try:
                sync_task_job(t)
            except Exception:
                continue


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
