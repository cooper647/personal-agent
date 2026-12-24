"""Personal agent profile stored in the per-user memory scope."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT
from app.database import SessionLocal
from app.models import Memory, utcnow_iso

DEFAULT_PROFILE: dict[str, str] = {
    "agent_name": "Zode-Agent",
    "agent_persona": "你是我的个人 Zode-Agent，擅长把问题拆解清楚，给出可执行建议。",
    "response_style": "先给结论，再给理由；简洁、直接、可执行。",
    "default_scene": "general",
    "memory_text": "",
    "workspace_root": str(PROJECT_ROOT / "workspace"),
}

PROFILE_KEYS = tuple(DEFAULT_PROFILE)


def profile_scope(owner_id: str | None) -> str:
    return f"user:{owner_id}" if owner_id else "user"


def get_profile(owner_id: str | None, db: Session | None = None) -> dict[str, str]:
    session = db or SessionLocal()
    close = db is None
    try:
        rows = session.scalars(
            select(Memory).where(
                Memory.scope == profile_scope(owner_id),
                Memory.key.in_(PROFILE_KEYS),
            )
        ).all()
        values = dict(DEFAULT_PROFILE)
        for row in rows:
            if isinstance(row.value, str):
                values[row.key] = row.value
        return values
    finally:
        if close:
            session.close()


def update_profile(
    owner_id: str | None,
    updates: dict[str, str],
    db: Session | None = None,
) -> dict[str, str]:
    session = db or SessionLocal()
    close = db is None
    try:
        scope = profile_scope(owner_id)
        for key, value in updates.items():
            if key not in DEFAULT_PROFILE:
                continue
            memory = session.scalar(
                select(Memory).where(
                    Memory.scope == scope,
                    Memory.key == key,
                )
            )
            if memory is None:
                session.add(Memory(scope=scope, key=key, value=value))
            else:
                memory.value = value
                memory.updated_at = utcnow_iso()
        session.commit()
    finally:
        if close:
            session.close()
    return get_profile(owner_id)
