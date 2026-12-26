from contextlib import asynccontextmanager
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure repository root is importable so `engine.api_runner` resolves cleanly
_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.api.v1 import (
    auth,
    cases,
    ci,
    dashboard,
    demo,
    demo_v3,
    executions,
    perf,
    projects,
    schedules,
    suites,
    ui_cases, ui_actions, ui_demo,
    v3,
    v3_ai,
    v3_public,
    workspace_v2,
)
from app.core.config import settings, validate_security_config
from app.core.database import init_db
from app.core.response import ok
from app.services.scheduler_service import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_security_config()
    await init_db()
    await start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for _router in (
    auth.router,
    dashboard.router,
    projects.router,
    cases.router,
    suites.router,
    executions.router,
    schedules.router,
    ui_cases.router, ui_actions.router, ui_demo.router,
    perf.router,
    ci.router,
    workspace_v2.router,
    v3.router,
    v3_ai.router,
    v3_public.router,
    demo_v3.router,
    demo.router,
):
    app.include_router(_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Root"])
async def root():
    return ok(
        {
            "service": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "docs_url": "/docs",
            "health_url": "/health",
        },
        message="QA-xx-Platform API is running",
    )


@app.get("/health", tags=["Health"])
async def health():
    return ok({"status": "healthy", "version": settings.VERSION})
