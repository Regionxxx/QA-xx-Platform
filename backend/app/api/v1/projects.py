from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import Environment, Project, User
from app.schemas.schemas import (
    EnvironmentCreate,
    EnvironmentUpdate,
    ProjectCreate,
    ProjectUpdate,
)

router = APIRouter(tags=["Projects & Environments"])


def _serialize_project(p: Project) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "owner_id": p.owner_id,
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def _serialize_env(e: Environment) -> dict:
    return {
        "id": e.id,
        "project_id": e.project_id,
        "name": e.name,
        "base_url": e.base_url,
        "headers": e.headers,
        "variables": e.variables,
        "created_at": e.created_at.isoformat(),
    }


@router.get("/projects")
async def list_projects(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (await db.execute(select(Project).order_by(Project.id.desc()))).scalars().all()
    return ok([_serialize_project(p) for p in rows])


@router.post("/projects")
async def create_project(
    payload: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "sdet")),
):
    dup = await db.execute(select(Project).where(Project.name == payload.name))
    if dup.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project name already exists")

    project = Project(name=payload.name, description=payload.description, owner_id=current_user.id)
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return ok(_serialize_project(project), message="created")


@router.put("/projects/{project_id}")
async def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description
    await db.commit()
    await db.refresh(project)
    return ok(_serialize_project(project), message="updated")


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    await db.delete(project)
    await db.commit()
    return ok({"deleted_id": project_id}, message="deleted")


@router.get("/projects/{project_id}/environments")
async def list_environments(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = (
        await db.execute(select(Environment).where(Environment.project_id == project_id).order_by(Environment.id.asc()))
    ).scalars().all()
    return ok([_serialize_env(e) for e in rows])


@router.post("/projects/{project_id}/environments")
async def create_environment(
    project_id: int,
    payload: EnvironmentCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    env = Environment(
        project_id=project_id,
        name=payload.name,
        base_url=payload.base_url,
        headers=payload.headers,
        variables=payload.variables,
    )
    db.add(env)
    await db.commit()
    await db.refresh(env)
    return ok(_serialize_env(env), message="created")


@router.put("/environments/{env_id}")
async def update_environment(
    env_id: int,
    payload: EnvironmentUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    env = (await db.execute(select(Environment).where(Environment.id == env_id))).scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")

    for field in ("name", "base_url", "headers", "variables"):
        val = getattr(payload, field)
        if val is not None:
            setattr(env, field, val)
    await db.commit()
    await db.refresh(env)
    return ok(_serialize_env(env), message="updated")


@router.delete("/environments/{env_id}")
async def delete_environment(
    env_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet")),
):
    env = (await db.execute(select(Environment).where(Environment.id == env_id))).scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Environment not found")
    await db.delete(env)
    await db.commit()
    return ok({"deleted_id": env_id}, message="deleted")
