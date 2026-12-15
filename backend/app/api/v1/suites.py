from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.response import ok
from app.core.security import get_current_user, require_roles
from app.models.entities import ApiCase, Project, SuiteCase, TestSuite, User
from app.schemas.schemas import TestSuiteCreate, TestSuiteUpdate

router = APIRouter(tags=["Test Suites"])


def _serialize_suite(s: TestSuite) -> dict:
    return {
        "id": s.id,
        "project_id": s.project_id,
        "name": s.name,
        "description": s.description,
        "variables": s.variables,
        "case_ids": [sc.case_id for sc in sorted(s.suite_cases, key=lambda x: x.sort_order)],
        "created_at": s.created_at.isoformat(),
    }


@router.get("/projects/{project_id}/suites")
async def list_suites(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = (
        select(TestSuite)
        .options(selectinload(TestSuite.suite_cases))
        .where(TestSuite.project_id == project_id)
        .order_by(TestSuite.id.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return ok([_serialize_suite(s) for s in rows])


@router.post("/projects/{project_id}/suites")
async def create_suite(
    project_id: int,
    payload: TestSuiteCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if payload.case_ids:
        valid_ids = set(
            (await db.execute(select(ApiCase.id).where(ApiCase.project_id == project_id, ApiCase.id.in_(payload.case_ids)))).scalars().all()
        )
        invalid = [cid for cid in payload.case_ids if cid not in valid_ids]
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Case IDs do not belong to project {project_id}: {invalid}",
            )

    suite = TestSuite(
        project_id=project_id,
        name=payload.name,
        description=payload.description,
        variables=payload.variables,
    )
    for idx, cid in enumerate(payload.case_ids):
        suite.suite_cases.append(SuiteCase(case_id=cid, sort_order=idx))

    db.add(suite)
    await db.commit()
    stmt = select(TestSuite).options(selectinload(TestSuite.suite_cases)).where(TestSuite.id == suite.id)
    suite = (await db.execute(stmt)).scalar_one()
    return ok(_serialize_suite(suite), message="created")


@router.put("/suites/{suite_id}")
async def update_suite(
    suite_id: int,
    payload: TestSuiteUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    stmt = select(TestSuite).options(selectinload(TestSuite.suite_cases)).where(TestSuite.id == suite_id)
    suite = (await db.execute(stmt)).scalar_one_or_none()
    if not suite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")

    if payload.case_ids:
        valid_ids = set(
            (await db.execute(select(ApiCase.id).where(ApiCase.project_id == suite.project_id, ApiCase.id.in_(payload.case_ids)))).scalars().all()
        )
        invalid = [cid for cid in payload.case_ids if cid not in valid_ids]
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Case IDs do not belong to project {suite.project_id}: {invalid}",
            )

    if payload.name is not None:
        suite.name = payload.name
    if payload.description is not None:
        suite.description = payload.description
    if payload.variables is not None:
        suite.variables = payload.variables
    if payload.case_ids is not None:
        suite.suite_cases.clear()
        for idx, cid in enumerate(payload.case_ids):
            suite.suite_cases.append(SuiteCase(case_id=cid, sort_order=idx))

    await db.commit()
    suite = (await db.execute(stmt)).scalar_one()
    return ok(_serialize_suite(suite), message="updated")


@router.delete("/suites/{suite_id}")
async def delete_suite(
    suite_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin", "sdet", "tester")),
):
    suite = (await db.execute(select(TestSuite).where(TestSuite.id == suite_id))).scalar_one_or_none()
    if not suite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test suite not found")
    await db.delete(suite)
    await db.commit()
    return ok({"deleted_id": suite_id}, message="deleted")
