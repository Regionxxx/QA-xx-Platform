from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
)


@event.listens_for(engine.sync_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    if settings.DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    # Ensure ORM models are imported before metadata.create_all
    from sqlalchemy import select
    from app.models import entities  # noqa: F401
    from app.models.entities import User

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Smooth upgrade: if users exist but no admin is assigned yet, promote the first user
    async with AsyncSessionLocal() as session:
        has_admin = (await session.execute(select(User).where(User.role == "admin").limit(1))).scalar_one_or_none()
        if not has_admin:
            first_user = (await session.execute(select(User).order_by(User.id.asc()).limit(1))).scalar_one_or_none()
            if first_user:
                first_user.role = "admin"
                await session.commit()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
