from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = BASE_DIR / "qa_platform.db"


class Settings:
    PROJECT_NAME: str = "QA-xx-Platform API"
    VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    DATABASE_URL: str = os.getenv(
        "QA_DATABASE_URL",
        f"sqlite+aiosqlite:///{DEFAULT_DB_PATH.as_posix()}",
    )
    JWT_SECRET_KEY: str = os.getenv("QA_JWT_SECRET_KEY", "qa-xx-platform-dev-secret-change-in-prod")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = int(os.getenv("QA_JWT_EXPIRE_MINUTES", "1440"))
    USE_PYTEST_RUNNER: bool = os.getenv("QA_USE_PYTEST_RUNNER", "true").lower() == "true"


settings = Settings()
