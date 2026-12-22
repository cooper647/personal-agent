"""ORM -> API response serializers."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.blackboard import Blackboard
from app.models import Artifact, Review, Task, TaskEvent, TaskFeedback, UsageRecord
from app.schemas import (
    ArtifactOut,
    BlackboardOut,
    EventOut,
    FeedbackOut,
    ReviewOut,
    TaskDetail,
    TaskOut,
    UsageOut,
)


def task_detail(db: Session, task: Task) -> TaskDetail:
    artifacts = list(
        db.scalars(
            select(Artifact)
            .where(Artifact.task_id == task.id)
            .order_by(Artifact.created_at, Artifact.id)
        ).all()
    )
    reviews = list(
        db.scalars(
            select(Review)
            .where(Review.task_id == task.id)
            .order_by(Review.round, Review.id)
        ).all()
    )
    usage = list(
        db.scalars(
            select(UsageRecord)
            .where(UsageRecord.task_id == task.id)
            .order_by(UsageRecord.id)
        ).all()
    )
    events = list(
        db.scalars(
            select(TaskEvent)
            .where(TaskEvent.task_id == task.id)
            .order_by(TaskEvent.id.desc())
            .limit(500)
        ).all()
    )
    events.reverse()
    entries = Blackboard(task.id).latest_entries()
    feedback = list(
        db.scalars(
            select(TaskFeedback)
            .where(TaskFeedback.task_id == task.id)
            .order_by(TaskFeedback.id)
        ).all()
    )
    blackboard = [
        BlackboardOut(
            key=entry.key,
            value=entry.value,
            author=entry.author,
            version=entry.version,
            created_at=entry.created_at,
        )
        for entry in entries
    ]
    final_entry = next((entry for entry in entries if entry.key == "final"), None)
    sources_entry = next((entry for entry in entries if entry.key == "sources"), None)
    sources = sources_entry.value if sources_entry and isinstance(sources_entry.value, list) else []
    return TaskDetail(
        **TaskOut.model_validate(task).model_dump(),
        artifacts=[ArtifactOut.model_validate(item) for item in artifacts],
        reviews=[ReviewOut.model_validate(item) for item in reviews],
        blackboard=blackboard,
        usage=[UsageOut.model_validate(item) for item in usage],
        events=[EventOut.model_validate(item) for item in events],
        final_draft=final_entry.value if final_entry else None,
        sources=sources,
        feedback=[FeedbackOut.model_validate(item) for item in feedback],
    )
