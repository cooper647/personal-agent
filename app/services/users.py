"""User creation helpers for team mode."""
from __future__ import annotations

import secrets

from app.core.security import hash_api_key
from app.database import SessionLocal
from app.models import User


def create_user(
    name: str,
    role: str = "member",
    daily_token_quota: int = 0,
) -> tuple[User, str]:
    token = "agent_" + secrets.token_urlsafe(32)
    user = User(
        name=name.strip()[:120] or "未命名成员",
        api_key_hash=hash_api_key(token),
        role=role if role in {"admin", "member"} else "member",
        daily_token_quota=max(0, int(daily_token_quota)),
    )
    with SessionLocal() as db:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user, token


def rotate_user_key(user_id: str) -> str | None:
    token = "agent_" + secrets.token_urlsafe(32)
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if user is None:
            return None
        user.api_key_hash = hash_api_key(token)
        db.commit()
    return token
