from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import BASE_DIR
from app.core.database import get_db
from app.core.response import ok
from app.core.security import decode_access_token, get_current_user, require_roles
from app.models.entities import Project, UiCase, UiReport, User
from app.schemas.schemas import UiCaseCreate, UiCaseUpdate, UiRunRequest
from engine.ui_runner import run_ui_case

router = APIRouter(tags=["UI Automation (Playwright)"])

SCREENSHOT_DIR = BASE_DIR / "ui_screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


def _serialize_ui_case(c: UiCase) -> dict:
    return {
        "id": c.id,
        "project_id": c.project_id,
        "name": c.name,
        "start_url": c.start_url,
        "steps": c.steps,
        "headless": c.headless,
        "description": c.description,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


def _serialize_ui_report(r: UiReport) -> dict:
    return {
        "id": r.id,
        "project_id": r.project_id,
        "case_id": r.case_id,
        "case_name": r.case_name,
        "status": r.status,
        "total_steps": r.total_steps,
        "passed_steps": r.passed_steps,
        "failed_steps": r.failed_steps,
        "duration_ms": r.duration_ms,
        "failure_screenshot": r.failure_screenshot,
        "failure_screenshot_url": f"/api/v1/ui-screenshots/{r.failure_screenshot}" if r.failure_screenshot else None,
        "error_message": r.error_message,
        "steps_detail": r.steps_detail,
        "created_at": r.created_at.isoformat(),
    }


@router.get("/projects/{project_id}/ui-cases")
async def list_ui_cases(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(UiCase).where(UiCase.project_id == project_id).order_by(UiCase.id.desc()))
    ).scalars().all()
    return ok([_serialize_ui_case(c) for c in rows])


@router.post("/projects/{project_id}/ui-cases")
async def create_ui_case(
    project_id: int,
    payload: UiCaseCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    case = UiCase(
        project_id=project_id,
        name=payload.name,
        start_url=payload.start_url,
        steps=payload.steps,
        headless=payload.headless,
        description=payload.description,
    )
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return ok(_serialize_ui_case(case), message="created")


@router.put("/ui-cases/{case_id}")
async def update_ui_case(
    case_id: int,
    payload: UiCaseUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    case = (await db.execute(select(UiCase).where(UiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="UI case not found")

    for field in ("name", "start_url", "steps", "headless", "description"):
        val = getattr(payload, field)
        if val is not None:
            setattr(case, field, val)
    await db.commit()
    await db.refresh(case)
    return ok(_serialize_ui_case(case), message="updated")


@router.delete("/ui-cases/{case_id}")
async def delete_ui_case(
    case_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    case = (await db.execute(select(UiCase).where(UiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="UI case not found")
    await db.delete(case)
    await db.commit()
    return ok({"deleted_id": case_id}, message="deleted")


@router.post("/ui-cases/{case_id}/run")
async def run_ui_case_endpoint(
    case_id: int,
    payload: Optional[UiRunRequest] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    case = (await db.execute(select(UiCase).where(UiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="UI case not found")

    headless = case.headless if (not payload or payload.headless is None) else payload.headless
    base_url = (payload.base_url if payload else "") or case.start_url

    result = await run_in_threadpool(
        run_ui_case,
        case.steps or [],
        base_url,
        headless,
        10000,
        str(SCREENSHOT_DIR),
    )

    report = UiReport(
        project_id=case.project_id,
        case_id=case.id,
        case_name=case.name,
        status=result["status"],
        total_steps=result["total_steps"],
        passed_steps=result["passed_steps"],
        failed_steps=result["failed_steps"],
        duration_ms=result["duration_ms"],
        failure_screenshot=result["failure_screenshot"],
        error_message=result["error_message"],
        steps_detail=result["steps"],
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return ok(_serialize_ui_report(report))


@router.get("/projects/{project_id}/ui-reports")
async def list_ui_reports(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(UiReport).where(UiReport.project_id == project_id).order_by(UiReport.id.desc()))
    ).scalars().all()
    return ok([_serialize_ui_report(r) for r in rows])


@router.get("/ui-screenshots/{filename}")
async def get_ui_screenshot(
    filename: str,
    token: Optional[str] = Query(default=None),
    authorization: Optional[str] = Header(default=None),
):
    raw_token = token
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    decode_access_token(raw_token)

    safe_name = Path(filename).name
    target = SCREENSHOT_DIR / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Screenshot not found")
    return FileResponse(str(target), media_type="image/png")
