from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    chat,
    knowledge,
    layouts,
    profile,
    scenes,
    settings as settings_api,
    skills,
    system,
    tasks,
    usage,
    users,
)
from app.config import get_settings
from app.database import init_db
from app.services.runtime import get_registry
from app.services.tasks import recover_stale_tasks, shutdown_executor

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    get_registry()
    recovered = recover_stale_tasks()
    if recovered:
        logger.warning("recovered %s interrupted task(s) on startup", recovered)
    yield
    shutdown_executor()


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="个人 Zode-Agent 平台：场景路由、主从评审、Skill 与资料库。",
        lifespan=lifespan,
    )
    application.include_router(system.router)
    application.include_router(tasks.router)
    application.include_router(skills.router)
    application.include_router(knowledge.router)
    application.include_router(usage.router)
    application.include_router(users.router)
    application.include_router(scenes.router)
    application.include_router(layouts.router)
    application.include_router(chat.router)
    application.include_router(profile.router)
    application.include_router(settings_api.router)

    @application.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; font-src 'self'; base-uri 'self'; "
            "form-action 'self'; frame-ancestors 'none'",
        )
        return response

    static_dir = settings.project_root / "app" / "static"
    if static_dir.exists():
        application.mount("/static", StaticFiles(directory=static_dir), name="static")

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @application.get("/favicon.svg", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(static_dir / "favicon.svg")

    return application


app = create_app()
