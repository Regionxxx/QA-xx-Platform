from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.config import DEFAULT_DEV_JWT_SECRET, validate_security_config  # noqa: E402
from app.core.url_guard import validate_outbound_url  # noqa: E402


def test_prod_rejects_default_or_short_jwt_secret():
    with pytest.raises(RuntimeError):
        validate_security_config(env="prod", jwt_secret=DEFAULT_DEV_JWT_SECRET)
    with pytest.raises(RuntimeError):
        validate_security_config(env="prod", jwt_secret="short")
    # Strong secret passes in prod
    validate_security_config(env="prod", jwt_secret="super-strong-prod-secret-2026-xyz")
    # Dev mode warns only and does not raise
    validate_security_config(env="dev", jwt_secret=DEFAULT_DEV_JWT_SECRET)


def test_ssrf_url_guard_schemes_and_private_toggle():
    # Non-HTTP(S) schemes are ALWAYS blocked
    with pytest.raises(HTTPException) as exc:
        validate_outbound_url("file:///etc/passwd", block_private=False)
    assert exc.value.status_code == 400

    # Local/intranet mode (block_private=False) allows local targets
    assert validate_outbound_url("http://127.0.0.1:8000/health", block_private=False) == "http://127.0.0.1:8000/health"

    # Public mode (block_private=True) blocks loopback, private, and cloud metadata IPs
    for bad_url in (
        "http://127.0.0.1:8000/health",
        "http://10.0.0.1/internal",
        "http://192.168.1.10/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]:8000/health",
    ):
        with pytest.raises(HTTPException) as blocked:
            validate_outbound_url(bad_url, block_private=True, allowed_hosts=[])
        assert blocked.value.status_code == 400

    # Explicit allowlist overrides private block
    assert (
        validate_outbound_url("http://127.0.0.1:8000/health", block_private=True, allowed_hosts=["127.0.0.1"])
        == "http://127.0.0.1:8000/health"
    )


def test_init_admin_env_bootstrap(monkeypatch):
    import asyncio
    from sqlalchemy import select
    from app.core import config, database
    from app.models.entities import User

    monkeypatch.setattr(config.settings, "INIT_ADMIN_USERNAME", "bootstrap_admin")
    monkeypatch.setattr(config.settings, "INIT_ADMIN_PASSWORD", "InitAdmin@2026")

    async def _check():
        # Run init_db against an isolated in-memory engine or check helper behavior
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

        eng = create_async_engine("sqlite+aiosqlite:///:memory:")
        sess_maker = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)
        monkeypatch.setattr(database, "engine", eng)
        monkeypatch.setattr(database, "AsyncSessionLocal", sess_maker)

        await database.init_db()
        async with sess_maker() as s:
            u = (await s.execute(select(User).where(User.username == "bootstrap_admin"))).scalar_one_or_none()
            assert u is not None
            assert u.role == "admin"
        await eng.dispose()

    asyncio.run(_check())
