"""Daily per-user token quota helpers."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Task, UsageRecord


def utc_day_start() -> str:
    return datetime.now(timezone.utc).date().isoformat() + "T00:00:00"


def daily_usage_for_owner(owner_id: str | None, db: Session | None = None) -> int:
    if not owner_id:
        return 0
    session = db or SessionLocal()
    close = db is None
    try:
        total = session.scalar(
            select(func.coalesce(func.sum(UsageRecord.total_tokens), 0))
            .join(Task, Task.id == UsageRecord.task_id)
            .where(
                Task.owner_id == owner_id,
                UsageRecord.created_at >= utc_day_start(),
            )
        )
        return int(total or 0)
    finally:
        if close:
            session.close()
