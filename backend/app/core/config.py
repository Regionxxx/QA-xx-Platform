from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = BASE_DIR / "qa_platform.db"
DEFAULT_DEV_JWT_SECRET = "qa-xx-platform-dev-secret-change-in-prod"


def _parse_csv(raw: str) -> List[str]:
    return [item.strip() for item in (raw or "").split(",") if item.strip()]


class Settings:
    PROJECT_NAME: str = "QA-xx-Platform API"
    VERSION: str = "4.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENV: str = os.getenv("QA_ENV", "dev").lower()
    DATABASE_URL: str = os.getenv(
        "QA_DATABASE_URL",
        f"sqlite+aiosqlite:///{DEFAULT_DB_PATH.as_posix()}",
    )
    JWT_SECRET_KEY: str = os.getenv("QA_JWT_SECRET_KEY", DEFAULT_DEV_JWT_SECRET)
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.getenv("QA_JWT_EXPIRE_MINUTES", "1440"))
    USE_PYTEST_RUNNER: bool = os.getenv("QA_USE_PYTEST_RUNNER", "true").lower() == "true"
    CORS_ORIGINS: List[str] = _parse_csv(
        os.getenv(
            "QA_CORS_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8080,http://localhost:8080",
        )
    )
    BLOCK_PRIVATE_NETWORK: bool = os.getenv("QA_BLOCK_PRIVATE_NETWORK", "false").lower() == "true"
    ALLOWED_OUTBOUND_HOSTS: List[str] = _parse_csv(os.getenv("QA_ALLOWED_HOSTS", ""))
    INIT_ADMIN_USERNAME: str = os.getenv("QA_INIT_ADMIN_USERNAME", "").strip()
    INIT_ADMIN_PASSWORD: str = os.getenv("QA_INIT_ADMIN_PASSWORD", "").strip()


settings = Settings()


def validate_security_config(
    env: str | None = None,
    jwt_secret: str | None = None,
) -> None:
    """Enforce strong JWT secret in prod mode; warn only in dev mode."""
    target_env = (env if env is not None else settings.ENV).lower()
    secret = jwt_secret if jwt_secret is not None else settings.JWT_SECRET_KEY
    is_weak = (not secret) or (secret == DEFAULT_DEV_JWT_SECRET) or (len(secret) < 16)

    if target_env == "prod" and is_weak:
        raise RuntimeError(
            "Security error: QA_JWT_SECRET_KEY must be set to a strong secret (>=16 chars) when QA_ENV=prod."
        )
    if is_weak:
        logger.warning(
            "Running in %s mode with default/weak QA_JWT_SECRET_KEY. Set a strong secret before production deployment.",
            target_env,
        )
