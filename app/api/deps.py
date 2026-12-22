"""Shared FastAPI dependencies and team-mode identity."""
from __future__ import annotations

import hmac
from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.security import hash_api_key
from app.database import SessionLocal
from app.models import User


@dataclass(frozen=True)
class CurrentUser:
    id: str
    name: str
    role: str = "member"
    owner_id: str | None = None
    daily_token_quota: int = 0

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _token_allowed_in_query(path: str) -> bool:
    # EventSource and <a download> cannot set an Authorization header.
    return path.endswith("/events") or path.endswith("/download")


def _extract_token(
    request: Request,
    authorization: str | None,
    x_api_key: str | None,
    token: str | None,
) -> str | None:
    supplied = x_api_key
    if authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    if not supplied and token and _token_allowed_in_query(request.url.path):
        supplied = token
    return supplied


def resolve_user(token: str | None, db: Session) -> CurrentUser:
    settings = get_settings()
    if token and settings.api_token and hmac.compare_digest(token, settings.api_token):
        return CurrentUser(
            id="admin",
            name="管理员",
            role="admin",
            owner_id=None,
            daily_token_quota=0,
        )
    if token:
        user = db.scalar(
            select(User).where(User.api_key_hash == hash_api_key(token))
        )
        if user is not None and user.enabled:
            return CurrentUser(
                id=user.id,
                name=user.name,
                role=user.role,
                owner_id=None if user.role == "admin" else user.id,
                daily_token_quota=user.daily_token_quota,
            )
    has_users = bool(db.scalar(select(func.count(User.id))) or 0)
    if not settings.api_token and not has_users:
        # Backwards-compatible single-user local mode.
        return CurrentUser(
            id="local",
            name="本地用户",
            role="admin",
            owner_id=None,
            daily_token_quota=0,
        )
    raise HTTPException(
        status_code=401,
        detail="需要有效的访问令牌：Authorization: Bearer <token> 或 X-API-Key",
    )


def require_auth(
    request: Request,
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    token: str | None = None,
) -> None:
    supplied = _extract_token(request, authorization, x_api_key, token)
    with SessionLocal() as db:
        resolve_user(supplied, db)


def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    token: str | None = None,
    db: Session = Depends(get_db),
) -> CurrentUser:
    supplied = _extract_token(request, authorization, x_api_key, token)
    return resolve_user(supplied, db)


def require_admin(current: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not current.is_admin:
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return current
