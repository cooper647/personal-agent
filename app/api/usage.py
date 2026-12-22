from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_db, require_auth
from app.models import Task, UsageRecord
from app.schemas import UsageOut, UsageSummary
from app.services.analytics import build_usage_summary

router = APIRouter(
    prefix="/api/usage",
    tags=["usage"],
    dependencies=[Depends(require_auth)],
)


@router.get("/summary", response_model=UsageSummary)
def usage_summary(
    days: int = Query(default=14, ge=1, le=90),
    current: CurrentUser = Depends(get_current_user),
) -> UsageSummary:
    return build_usage_summary(
        days=days, recent_limit=50, owner_id=current.owner_id
    )


@router.get("/records", response_model=list[UsageOut])
def usage_records(
    limit: int = Query(default=100, ge=1, le=500),
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UsageRecord]:
    query = select(UsageRecord).order_by(UsageRecord.id.desc()).limit(limit)
    if not current.is_admin:
        query = (
            select(UsageRecord)
            .join(Task, Task.id == UsageRecord.task_id)
            .where(Task.owner_id == current.owner_id)
            .order_by(UsageRecord.id.desc())
            .limit(limit)
        )
    return list(db.scalars(query).all())
