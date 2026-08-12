from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta

from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import AuthSession, User, utc_now

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
PASSWORD_HASHER = PasswordHash.recommended()
# Equalizes the expensive verification path for unknown usernames.
DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash(secrets.token_urlsafe(32))


class AuthenticationError(Exception):
    pass


class SessionExpiredError(AuthenticationError):
    pass


class CsrfError(AuthenticationError):
    pass


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: AuthSession


@dataclass(frozen=True)
class NewSession:
    token: str
    csrf_token: str
    expires_at: datetime


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def validate_username(username: str) -> str:
    username = username.strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError(
            "username may only contain letters, numbers, dot, underscore, and hyphen"
        )
    return username


def validate_admin_password(password: str) -> None:
    if len(password) < 12:
        raise ValueError("password must contain at least 12 characters")
    if len(password) > 1024:
        raise ValueError("password is too long")
    classes = sum(
        (
            any(character.islower() for character in password),
            any(character.isupper() for character in password),
            any(character.isdigit() for character in password),
            any(not character.isalnum() for character in password),
        )
    )
    if classes < 3:
        raise ValueError("password must use at least three character classes")


def create_admin(
    db: Session, username: str, password: str, replace_existing: bool = False
) -> User:
    username = validate_username(username)
    validate_admin_password(password)
    user = db.scalar(select(User).where(User.username == username))
    if user is not None and not replace_existing:
        raise ValueError("user already exists; use --replace to reset its password")
    password_digest = PASSWORD_HASHER.hash(password)
    if user is None:
        user = User(username=username, password_hash=password_digest, is_active=True)
        db.add(user)
    else:
        user.password_hash = password_digest
        user.is_active = True
        db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    db.commit()
    db.refresh(user)
    return user


def verify_credentials(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    password_digest = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    try:
        verified = PASSWORD_HASHER.verify(password, password_digest)
    except (TypeError, ValueError):
        verified = False
    if not verified or user is None or not user.is_active:
        return None
    return user


def create_auth_session(db: Session, user: User, settings: Settings) -> NewSession:
    token = secrets.token_urlsafe(48)
    csrf_token = secrets.token_urlsafe(32)
    now = utc_now()
    expires_at = now + timedelta(seconds=settings.session_ttl_seconds)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=token_hash(token),
            csrf_hash=token_hash(csrf_token),
            created_at=now,
            last_seen_at=now,
            expires_at=expires_at,
        )
    )
    db.commit()
    return NewSession(token=token, csrf_token=csrf_token, expires_at=expires_at)


def authenticate_session(db: Session, token: str | None) -> AuthContext:
    if not token:
        raise AuthenticationError("authentication required")
    row = db.execute(
        select(AuthSession, User)
        .join(User, User.id == AuthSession.user_id)
        .where(AuthSession.token_hash == token_hash(token))
    ).one_or_none()
    if row is None:
        raise AuthenticationError("invalid session")
    auth_session, user = row
    now = utc_now()
    if auth_session.revoked_at is not None:
        raise AuthenticationError("invalid session")
    if auth_session.expires_at <= now:
        auth_session.revoked_at = now
        db.commit()
        raise SessionExpiredError("session expired")
    if not user.is_active:
        raise AuthenticationError("inactive user")

    if (now - auth_session.last_seen_at) >= timedelta(minutes=5):
        auth_session.last_seen_at = now
        db.commit()
    return AuthContext(user=user, session=auth_session)


def verify_csrf(context: AuthContext, csrf_token: str | None) -> None:
    if not csrf_token:
        raise CsrfError("missing CSRF token")
    supplied = token_hash(csrf_token)
    if not hmac.compare_digest(supplied, context.session.csrf_hash):
        raise CsrfError("invalid CSRF token")


def revoke_session(db: Session, context: AuthContext) -> None:
    context.session.revoked_at = utc_now()
    db.commit()


class LoginRateLimiter:
    max_tracked_clients = 10_000

    def __init__(self, settings: Settings):
        self.limit = settings.login_rate_limit
        self.window = float(settings.login_rate_window_seconds)
        self._attempts: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            attempts = self._attempts.get(key)
            if attempts is None:
                while len(self._attempts) >= self.max_tracked_clients:
                    self._attempts.popitem(last=False)
                attempts = deque()
                self._attempts[key] = attempts
            else:
                self._attempts.move_to_end(key)
            while attempts and now - attempts[0] >= self.window:
                attempts.popleft()
            if len(attempts) >= self.limit:
                retry_after = max(1, int(self.window - (now - attempts[0])) + 1)
                return False, retry_after
            attempts.append(now)
            return True, 0

    def clear(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)
