"""Task event log.  Events are both the UI timeline and the audit trail."""
from __future__ import annotations

import logging
from typing import Any

from app.database import SessionLocal
from app.models import TaskEvent

logger = logging.getLogger(__name__)


def emit_event(
    task_id: str,
    event_type: str,
    message: str = "",
    payload: dict[str, Any] | None = None,
) -> int | None:
    """Append an event and return its id.  Never raises into the caller."""
    try:
        with SessionLocal() as db:
            event = TaskEvent(
                task_id=task_id,
                type=event_type,
                message=message[:4000],
                payload=payload or {},
            )
            db.add(event)
            db.commit()
            return event.id
    except Exception:  # pragma: no cover - defensive logging path
        logger.exception("failed to emit event %s for task %s", event_type, task_id)
        return None
