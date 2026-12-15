from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import ok
from app.core.security import (
    VALID_ROLES,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.models.entities import User
from app.schemas.schemas import UserAdminUpdate, UserLoginRequest, UserRegisterRequest

router = APIRouter(prefix="/auth", tags=["Auth & RBAC"])


def _serialize_user(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "role": u.role,
        "is_active": u.is_active,
        "created_at": u.created_at.isoformat(),
    }


@router.post("/register")
async def register(payload: UserRegisterRequest, db: AsyncSession = Depends(get_db)):
    exists = await db.execute(select(User).where(User.username == payload.username))
    if exists.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already exists")

    requested_role = (payload.role or "tester").lower()
    if requested_role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{requested_role}'. Must be one of {sorted(VALID_ROLES)}",
        )

    # First registered user automatically becomes platform admin
    user_count = (await db.execute(select(func.count(User.id)))).scalar() or 0
    assigned_role = "admin" if user_count == 0 else requested_role

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=assigned_role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return ok(_serialize_user(user), message="registered")


@router.post("/login")
async def login(payload: UserLoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    token = create_access_token(user.id, user.username, user.role)
    return ok(
        {
            "access_token": token,
            "token_type": "bearer",
            "user": {"id": user.id, "username": user.username, "role": user.role},
        }
    )


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return ok(_serialize_user(current_user))


@router.get("/users")
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    rows = (await db.execute(select(User).order_by(User.id.asc()))).scalars().all()
    return ok([_serialize_user(u) for u in rows])


@router.patch("/users/{user_id}")
async def update_user_role(
    user_id: int,
    payload: UserAdminUpdate,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(require_roles("admin")),
):
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if target.id == admin_user.id:
        if payload.is_active is False:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot disable your own admin account")
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot demote your own admin role")

    if payload.role is not None:
        if payload.role not in VALID_ROLES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active

    await db.commit()
    await db.refresh(target)
    return ok(_serialize_user(target), message="updated")
