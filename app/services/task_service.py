"""Task creation helpers shared by create/retry endpoints."""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.events import emit_event
from app.models import Task
from app.services.tasks import submit_task


def quick_title(prompt: str) -> str:
    line = (prompt or "").strip().splitlines()[0] if (prompt or "").strip() else ""
    line = re.sub(r"\s+", " ", line).strip()
    return line[:60] or "新任务"


def create_task(
    db: Session,
    prompt: str,
    scene: str = "auto",
    params: dict[str, Any] | None = None,
    owner_id: str | None = None,
) -> Task:
    settings = get_settings()
    params = dict(params or {})
    review = params.get("review")
    if review is None:
        review = settings.review_default
    if params.get("fast"):
        review = False
    task = Task(
        owner_id=owner_id,
        prompt=prompt,
        scene=scene,
        title=quick_title(prompt),
        status="queued",
        review_enabled=bool(review),
        params=params,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    emit_event(
        task.id,
        "task.queued",
        "任务已进入队列",
        {"scene": task.scene, "review_enabled": task.review_enabled},
    )
    submit_task(task.id)
    if settings.sync_tasks:
        db.expire_all()
        task = db.get(Task, task.id)
    return task
