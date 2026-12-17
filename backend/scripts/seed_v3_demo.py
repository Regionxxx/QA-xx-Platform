"""Ensure the V3 local demo admin account exists.

Usage (from repo root, with the backend dependencies available):
    python backend/scripts/seed_v3_demo.py

Honors QA_DATABASE_URL exactly like the backend. Creates/updates:
    username: qa_lead
    password: password123
    role:     admin
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from sqlalchemy import select  # noqa: E402

from app.core.database import AsyncSessionLocal, init_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.entities import Environment, Project, User  # noqa: E402

DEMO_USERNAME = "qa_lead"
DEMO_PASSWORD = "password123"


async def main() -> None:
    url = os.environ.get("QA_DATABASE_URL", "")
    if not url.startswith("sqlite+aiosqlite:///") or Path(url.split("///", 1)[1]).resolve() == (_BACKEND_DIR / "qa_platform.db").resolve():
        raise SystemExit("Set QA_DATABASE_URL to a disposable local SQLite demo database.")
    await init_db()
    async with AsyncSessionLocal() as db:
        user = (await db.execute(select(User).where(User.username == DEMO_USERNAME))).scalar_one_or_none()
        if user is None:
            db.add(
                User(
                    username=DEMO_USERNAME,
                    password_hash=hash_password(DEMO_PASSWORD),
                    role="admin",
                    is_active=True,
                )
            )
            print(f"created demo admin: {DEMO_USERNAME} / {DEMO_PASSWORD}")
        else:
            user.password_hash = hash_password(DEMO_PASSWORD)
            user.role = "admin"
            user.is_active = True
            print(f"updated demo admin: {DEMO_USERNAME} / {DEMO_PASSWORD}")
        await db.flush()
        if (await db.execute(select(Project.id).limit(1))).first() is None:
            owner = (await db.execute(select(User).where(User.username == DEMO_USERNAME))).scalar_one()
            project = Project(name="云管平台全链路质量演示", owner_id=owner.id)
            db.add(project)
            await db.flush()
            db.add(Environment(project_id=project.id, name="LOCAL", base_url="http://127.0.0.1:8000"))
        await db.commit()


if __name__ == "__main__":
    asyncio.run(main())
