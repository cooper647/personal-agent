"""Shared blackboard: versioned, task-scoped working memory for agents."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import BlackboardEntry


class Blackboard:
    def __init__(self, task_id: str):
        self.task_id = task_id

    def write(self, key: str, value: Any, author: str = "system") -> BlackboardEntry:
        with SessionLocal() as db:
            current = db.scalar(
                select(func.max(BlackboardEntry.version)).where(
                    BlackboardEntry.task_id == self.task_id,
                    BlackboardEntry.key == key,
                )
            )
            entry = BlackboardEntry(
                task_id=self.task_id,
                key=key,
                value=value,
                author=author,
                version=(current or 0) + 1,
            )
            db.add(entry)
            db.commit()
            db.refresh(entry)
            return entry

    def read_latest(self, key: str) -> Any | None:
        with SessionLocal() as db:
            entry = db.scalar(
                select(BlackboardEntry)
                .where(
                    BlackboardEntry.task_id == self.task_id,
                    BlackboardEntry.key == key,
                )
                .order_by(BlackboardEntry.version.desc())
                .limit(1)
            )
            return entry.value if entry else None

    def latest_entries(self) -> list[BlackboardEntry]:
        """Latest version of every key, newest key first."""
        with SessionLocal() as db:
            rows = db.scalars(
                select(BlackboardEntry)
                .where(BlackboardEntry.task_id == self.task_id)
                .order_by(BlackboardEntry.id.desc())
            ).all()
            seen: set[str] = set()
            result: list[BlackboardEntry] = []
            for row in rows:
                if row.key in seen:
                    continue
                seen.add(row.key)
                result.append(row)
            return result
