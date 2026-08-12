from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import Database
from app.security import (
    AuthContext,
    AuthenticationError,
    CsrfError,
    SessionExpiredError,
    authenticate_session,
    verify_csrf,
)
from app.services.metrics import MetricsService


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_db(
    database: Annotated[Database, Depends(get_database)],
) -> Generator[Session, None, None]:
    yield from database.session()


def get_metrics_service(request: Request) -> MetricsService:
    return request.app.state.metrics_service


def require_auth(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    try:
        return authenticate_session(
            db, request.cookies.get(settings.session_cookie_name)
        )
    except SessionExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_EXPIRED", "message": "登录已过期"},
        ) from exc
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "请先登录"},
        ) from exc


def require_csrf(
    context: Annotated[AuthContext, Depends(require_auth)],
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> AuthContext:
    try:
        verify_csrf(context, csrf_token)
    except CsrfError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CSRF_FAILED", "message": "请求安全校验失败"},
        ) from exc
    return context


Authenticated = Annotated[AuthContext, Depends(require_auth)]
CsrfProtected = Annotated[AuthContext, Depends(require_csrf)]
DatabaseSession = Annotated[Session, Depends(get_db)]
Metrics = Annotated[MetricsService, Depends(get_metrics_service)]
AppSettings = Annotated[Settings, Depends(get_settings)]
