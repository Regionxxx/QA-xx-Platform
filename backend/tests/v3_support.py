"""V3 workbench API tests (temporary SQLite database, no external network)."""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
for _p in (str(_REPO_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Isolated database for this module; must be set before importing app settings.
_TMP_DIR = Path(tempfile.mkdtemp(prefix="qa_v3_test_"))
_TEST_DB = _TMP_DIR / "qa_platform_v3_test.db"
os.environ["QA_DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB.as_posix()}"

from app.main import app  # noqa: E402


from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.entities import User


@pytest.fixture(scope="module")
def v3_project():
    with TestClient(app) as client:
        username = "v3_" + uuid.uuid4().hex[:8]
        password = "Pass123456"

        async def seed_owner():
            # A non-admin owner exercises project-specific approval independently
            # of which test module registered the first account.
            async with AsyncSessionLocal() as db:
                db.add(User(username=username,
                            password_hash=hash_password(password), role="sdet"))
                await db.commit()

        client.portal.call(seed_owner)
        login = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
        proj = client.post(
            "/api/v1/projects",
            headers=headers,
            json={"name": f"V3 automated workbench {uuid.uuid4().hex[:8]}", "description": "V3 test project"},
        )
        assert proj.status_code in (200, 201), proj.text
        pid = proj.json()["data"]["id"]
        yield client, headers, pid
