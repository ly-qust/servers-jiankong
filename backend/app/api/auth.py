from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.dependencies import (
    AppSettings,
    Authenticated,
    CsrfProtected,
    DatabaseSession,
)
from app.schemas import LoginRequest, LoginResponse, MessageResponse, UserPublic
from app.security import (
    create_auth_session,
    revoke_session,
    verify_credentials,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DatabaseSession,
    settings: AppSettings,
) -> LoginResponse:
    client_key = request.client.host if request.client else "unknown"
    allowed, retry_after = request.app.state.login_rate_limiter.allow(client_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "RATE_LIMITED", "message": "登录尝试过于频繁"},
            headers={"Retry-After": str(retry_after)},
        )

    user = verify_credentials(db, payload.username.strip(), payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "用户名或密码错误"},
        )
    request.app.state.login_rate_limiter.clear(client_key)
    auth_session = create_auth_session(db, user, settings)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=auth_session.token,
        max_age=settings.session_ttl_seconds,
        expires=auth_session.expires_at,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=auth_session.csrf_token,
        max_age=settings.session_ttl_seconds,
        expires=auth_session.expires_at,
        path="/",
        secure=settings.cookie_secure,
        httponly=False,
        samesite="lax",
    )
    return LoginResponse(
        user=UserPublic.model_validate(user),
        expires_at=auth_session.expires_at,
        csrf_token=auth_session.csrf_token,
    )


@router.get("/me", response_model=UserPublic)
def me(context: Authenticated) -> UserPublic:
    return UserPublic.model_validate(context.user)


@router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    context: CsrfProtected,
    db: DatabaseSession,
    settings: AppSettings,
) -> MessageResponse:
    revoke_session(db, context)
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return MessageResponse(message="已退出登录")
