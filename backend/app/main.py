from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.router import api_router
from app.config import Settings, get_settings
from app.db import Database
from app.security import LoginRateLimiter
from app.services.metrics import MetricsService


def create_app(settings: Settings | None = None) -> FastAPI:
    configured = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        database = Database(configured)
        await asyncio.to_thread(database.initialize)
        metrics_service = MetricsService(configured, database.session_factory)
        application.state.database = database
        application.state.metrics_service = metrics_service
        application.state.login_rate_limiter = LoginRateLimiter(configured)
        await metrics_service.start()
        try:
            yield
        finally:
            await metrics_service.stop()
            database.close()

    application = FastAPI(
        title=configured.app_name,
        version=__version__,
        docs_url=None if configured.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if configured.is_production else "/api/openapi.json",
        lifespan=lifespan,
    )
    application.state.settings = configured
    application.add_middleware(
        CORSMiddleware,
        allow_origins=configured.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Accept", "Content-Type", "X-CSRF-Token"],
        max_age=600,
    )

    @application.middleware("http")
    async def request_security(request: Request, call_next):
        try:
            response = await asyncio.wait_for(
                call_next(request), timeout=configured.request_timeout_seconds
            )
        except asyncio.TimeoutError:
            return JSONResponse(
                status_code=504,
                content={
                    "detail": {
                        "code": "REQUEST_TIMEOUT",
                        "message": "请求处理超时",
                    }
                },
            )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    application.include_router(api_router)
    return application


app = create_app()
