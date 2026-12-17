from __future__ import annotations

"""V3 public capability endpoints: component/adapter registry."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user
from app.models.entities import Project, User
from app.services.v3_adapters import build_adapter_registry

router = APIRouter(tags=["V3.0 Public Components & Adapters"])


@router.get("/projects/{project_id}/v3/adapters")
async def get_v3_adapters(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="项目不存在")
    return ok(build_adapter_registry())
