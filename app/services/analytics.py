"""Dashboard and usage aggregations (kept out of the route handlers)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import (
    Artifact,
    KnowledgeDoc,
    SkillRecord,
    Task,
    TaskFeedback,
    UsageRecord,
)
from app.schemas import (
    DashboardOut,
    TaskOut,
    UsageOut,
    UsageSummary,
    UsageTotals,
)


def _days(days: int) -> list[str]:
    today = datetime.now(timezone.utc).date()
    return [(today - timedelta(days=offset)).isoformat() for offset in range(days - 1, -1, -1)]


def build_usage_summary(
    days: int = 14,
    recent_limit: int = 50,
    owner_id: str | None = None,
) -> UsageSummary:
    with SessionLocal() as db:
        if owner_id:
            records = list(
                db.scalars(
                    select(UsageRecord)
                    .join(Task, Task.id == UsageRecord.task_id)
                    .where(Task.owner_id == owner_id)
                    .order_by(UsageRecord.id.desc())
                ).all()
            )
            tasks = {
                task.id: task
                for task in db.scalars(
                    select(Task).where(Task.owner_id == owner_id)
                ).all()
            }
        else:
            records = list(
                db.scalars(
                    select(UsageRecord).order_by(UsageRecord.id.desc())
                ).all()
            )
            tasks = {task.id: task for task in db.scalars(select(Task)).all()}

    totals = UsageTotals(
        tokens=sum(record.total_tokens for record in records),
        cost=round(sum(record.cost for record in records), 6),
        calls=len(records),
    )
    by_tier: dict[str, dict[str, Any]] = {}
    by_scene: dict[str, dict[str, Any]] = {}
    by_agent: dict[str, dict[str, Any]] = {}
    by_day: dict[str, dict[str, Any]] = {day: {"date": day, "tokens": 0, "cost": 0.0, "calls": 0} for day in _days(days)}

    for record in records:
        for bucket, key in (
            (by_tier, record.tier),
            (by_agent, record.agent),
            (by_scene, _scene_of(record, tasks)),
        ):
            item = bucket.setdefault(
                key, {"key": key, "tokens": 0, "cost": 0.0, "calls": 0}
            )
            item["tokens"] += record.total_tokens
            item["cost"] += record.cost
            item["calls"] += 1
        day = record.created_at[:10]
        if day in by_day:
            by_day[day]["tokens"] += record.total_tokens
            by_day[day]["cost"] += record.cost
            by_day[day]["calls"] += 1

    def sorted_bucket(bucket: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        result = []
        for item in bucket.values():
            item = dict(item)
            item["cost"] = round(item["cost"], 6)
            result.append(item)
        result.sort(key=lambda item: item["tokens"], reverse=True)
        return result

    return UsageSummary(
        totals=totals,
        by_tier=sorted_bucket(by_tier),
        by_scene=sorted_bucket(by_scene),
        by_agent=sorted_bucket(by_agent),
        by_day=list(by_day.values()),
        recent=[UsageOut.model_validate(record) for record in records[:recent_limit]],
    )


def _scene_of(record: UsageRecord, tasks: dict[str, Task]) -> str:
    if not record.task_id:
        return "system"
    task = tasks.get(record.task_id)
    if task is None:
        return "unknown"
    return task.resolved_scene or task.scene or "unknown"


def build_dashboard(owner_id: str | None = None) -> DashboardOut:
    with SessionLocal() as db:
        task_query = select(Task).order_by(Task.created_at.desc())
        if owner_id:
            task_query = task_query.where(Task.owner_id == owner_id)
        tasks = list(db.scalars(task_query).all())
        artifact_query = select(func.count(Artifact.id)).join(
            Task, Task.id == Artifact.task_id
        )
        knowledge_query = select(func.count(KnowledgeDoc.id))
        if owner_id:
            artifact_query = artifact_query.where(Task.owner_id == owner_id)
            knowledge_query = knowledge_query.where(
                KnowledgeDoc.owner_id == owner_id
            )
        artifacts_total = db.scalar(artifact_query) or 0
        knowledge_docs = db.scalar(knowledge_query) or 0
        skills_enabled = (
            db.scalar(select(func.count(SkillRecord.id)).where(SkillRecord.enabled.is_(True)))
            or 0
        )
        feedback_query = select(TaskFeedback).join(
            Task, Task.id == TaskFeedback.task_id
        )
        if owner_id:
            feedback_query = feedback_query.where(Task.owner_id == owner_id)
        feedback_rows = list(db.scalars(feedback_query).all())
    usage = build_usage_summary(days=14, recent_limit=0, owner_id=owner_id)
    by_scene: dict[str, dict[str, Any]] = {}
    for task in tasks:
        scene = task.resolved_scene or task.scene or "unknown"
        item = by_scene.setdefault(scene, {"key": scene, "total": 0, "succeeded": 0})
        item["total"] += 1
        if task.status == "succeeded":
            item["succeeded"] += 1
    return DashboardOut(
        tasks_total=len(tasks),
        tasks_succeeded=sum(1 for task in tasks if task.status == "succeeded"),
        tasks_running=sum(1 for task in tasks if task.status in {"queued", "running"}),
        tokens_total=usage.totals.tokens,
        cost_total=usage.totals.cost,
        artifacts_total=int(artifacts_total),
        knowledge_docs=int(knowledge_docs),
        skills_enabled=int(skills_enabled),
        feedback_count=len(feedback_rows),
        avg_rating=(
            round(
                sum(row.rating for row in feedback_rows if row.rating)
                / max(1, sum(1 for row in feedback_rows if row.rating)),
                2,
            )
            if feedback_rows
            else 0.0
        ),
        adopted_rate=(
            round(
                sum(1 for row in feedback_rows if row.adopted)
                / len(feedback_rows),
                2,
            )
            if feedback_rows
            else 0.0
        ),
        recent_tasks=[TaskOut.model_validate(task) for task in tasks[:6]],
        by_scene=list(by_scene.values()),
        daily=usage.by_day,
    )
