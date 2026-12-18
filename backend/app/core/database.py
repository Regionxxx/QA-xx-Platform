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
    import logging
    from sqlalchemy import select
    from app.core.security import hash_password
    from app.models import entities  # noqa: F401
    from app.models.entities import User, V3DemoSeedUser

    logger = logging.getLogger(__name__)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if settings.DATABASE_URL.startswith("sqlite"):
            from sqlalchemy import text

            cols = (await conn.execute(text("PRAGMA table_info(api_cases)"))).fetchall()
            col_names = {row[1] for row in cols}
            if cols and "dataset" not in col_names:
                await conn.execute(text("ALTER TABLE api_cases ADD COLUMN dataset JSON NOT NULL DEFAULT '[]'"))

            # Seed real demo business tables for authentic SQL persistence & Pre/Post Delta verification
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS t_cloud_orders (
                        order_id TEXT PRIMARY KEY,
                        tenant_id TEXT NOT NULL,
                        product TEXT NOT NULL,
                        quantity INTEGER NOT NULL,
                        status TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS t_tenant_quota (
                        tenant_id TEXT PRIMARY KEY,
                        order_count INTEGER NOT NULL,
                        vcpu_used INTEGER NOT NULL,
                        quota_limit INTEGER NOT NULL
                    )
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS t_iam_audit_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL,
                        login_status TEXT NOT NULL,
                        fail_count INTEGER NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
            )
            await conn.execute(
                text(
                    "INSERT OR IGNORE INTO t_tenant_quota (tenant_id, order_count, vcpu_used, quota_limit) VALUES ('gov_tenant', 4, 16, 100), ('ops_admin', 2, 8, 200)"
                )
            )
            await conn.execute(
                text(
                    "INSERT OR IGNORE INTO t_cloud_orders (order_id, tenant_id, product, quantity, status, created_at) VALUES ('ORD-2026A81', 'gov_tenant', 'ecs-4c8g', 1, 'CREATED', '2026-12-15 19:00:00')"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO t_iam_audit_log (username, login_status, fail_count, created_at) SELECT 'gov_tenant', 'SUCCESS', 0, '2026-12-15 19:00:00' WHERE NOT EXISTS (SELECT 1 FROM t_iam_audit_log)"
                )
            )

    async with AsyncSessionLocal() as session:
        # V3 demo target: preset candidate users for runtime dynamic extraction demos.
        try:
            from sqlalchemy import func

            seed_count = (await session.execute(select(func.count(V3DemoSeedUser.id)))).scalar() or 0
            if seed_count == 0:
                for i in range(1, 21):
                    session.add(
                        V3DemoSeedUser(
                            phone=f"139{10000000 + i:08d}",
                            id_no=f"11010119900101{i:04d}",
                            name=f"巡检用户{i:02d}",
                            status="READY",
                        )
                    )
                await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("Failed to seed V3 demo candidate users")

        has_admin = (await session.execute(select(User).where(User.role == "admin").limit(1))).scalar_one_or_none()
        if not has_admin:
            # Enterprise bootstrap: create initial admin from env vars if provided
            if settings.INIT_ADMIN_USERNAME and settings.INIT_ADMIN_PASSWORD:
                existing = (
                    await session.execute(select(User).where(User.username == settings.INIT_ADMIN_USERNAME))
                ).scalar_one_or_none()
                if existing:
                    existing.role = "admin"
                else:
                    session.add(
                        User(
                            username=settings.INIT_ADMIN_USERNAME,
                            password_hash=hash_password(settings.INIT_ADMIN_PASSWORD),
                            role="admin",
                        )
                    )
                await session.commit()
                logger.info("Bootstrapped initial admin user '%s' from environment variables.", settings.INIT_ADMIN_USERNAME)
                return

            # Smooth upgrade fallback: promote first existing user if no admin exists yet
            first_user = (await session.execute(select(User).order_by(User.id.asc()).limit(1))).scalar_one_or_none()
            if first_user:
                first_user.role = "admin"
                await session.commit()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
