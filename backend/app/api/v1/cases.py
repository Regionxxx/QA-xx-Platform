from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user
from app.models.entities import ApiCase, Environment, Project, User
from app.schemas.schemas import ApiCaseCreate, ApiCaseUpdate, ApiDebugRequest
from engine.api_runner import execute_single_request

router = APIRouter(tags=["API Cases"])


def _serialize_case(c: ApiCase) -> dict:
    return {
        "id": c.id,
        "project_id": c.project_id,
        "name": c.name,
        "method": c.method,
        "path": c.path,
        "headers": c.headers,
        "params": c.params,
        "body": c.body,
        "extractors": c.extractors,
        "assertions": c.assertions,
        "description": c.description,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


@router.get("/projects/{project_id}/api-cases")
async def list_cases(
    project_id: int,
    keyword: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(ApiCase).where(ApiCase.project_id == project_id)
    if keyword:
        stmt = stmt.where(ApiCase.name.contains(keyword))
    rows = (await db.execute(stmt.order_by(ApiCase.id.desc()))).scalars().all()
    return ok([_serialize_case(c) for c in rows])


@router.post("/projects/{project_id}/api-cases")
async def create_case(
    project_id: int,
    payload: ApiCaseCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    case = ApiCase(
        project_id=project_id,
        name=payload.name,
        method=payload.method.upper(),
        path=payload.path,
        headers=payload.headers,
        params=payload.params,
        body=payload.body,
        extractors=payload.extractors,
        assertions=payload.assertions,
        description=payload.description,
    )
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return ok(_serialize_case(case), message="created")


@router.put("/api-cases/{case_id}")
async def update_case(
    case_id: int,
    payload: ApiCaseUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    case = (await db.execute(select(ApiCase).where(ApiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API case not found")

    for field in ("name", "method", "path", "headers", "params", "body", "extractors", "assertions", "description"):
        val = getattr(payload, field)
        if val is not None:
            setattr(case, field, val.upper() if field == "method" else val)
    await db.commit()
    await db.refresh(case)
    return ok(_serialize_case(case), message="updated")


@router.delete("/api-cases/{case_id}")
async def delete_case(
    case_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    case = (await db.execute(select(ApiCase).where(ApiCase.id == case_id))).scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API case not found")
    await db.delete(case)
    await db.commit()
    return ok({"deleted_id": case_id}, message="deleted")


@router.post("/api-cases/debug")
async def debug_request(
    payload: ApiDebugRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    base_url = payload.base_url
    env_headers = {}
    context_vars = dict(payload.variables)

    if payload.env_id is not None:
        env = (await db.execute(select(Environment).where(Environment.id == payload.env_id))).scalar_one_or_none()
        if not env:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
        base_url = base_url or env.base_url
        env_headers = dict(env.headers or {})
        merged_vars = dict(env.variables or {})
        merged_vars.update(context_vars)
        context_vars = merged_vars

    detail = await run_in_threadpool(
        execute_single_request,
        {
            "id": 0,
            "name": "Online Debug",
            "method": payload.method.upper(),
            "path": payload.path,
            "headers": payload.headers,
            "params": payload.params,
            "body": payload.body,
            "extractors": payload.extractors,
            "assertions": payload.assertions,
        },
        base_url,
        env_headers,
        context_vars,
    )
    return ok(detail)
