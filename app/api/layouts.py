from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_db
from app.models import Memory, utcnow_iso
from app.schemas import LayoutConfig, WidgetConfig

router = APIRouter(prefix="/api/layout", tags=["layout"])

LAYOUT_KEY = "layout:canvas"

DEFAULT_LAYOUT = LayoutConfig(
    columns=12,
    widgets=[
        WidgetConfig(type="ledger", span=4),
        WidgetConfig(type="composer", span=8),
        WidgetConfig(type="recent", span=8),
        WidgetConfig(type="usage", span=4),
        WidgetConfig(type="scenes", span=6),
        WidgetConfig(type="skills", span=3),
        WidgetConfig(type="feedback", span=3),
    ],
)


def _scope(current: CurrentUser) -> str:
    return f"user:{current.owner_id}" if current.owner_id else "user"


@router.get("", response_model=LayoutConfig)
def get_layout(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LayoutConfig:
    memory = db.scalar(
        select(Memory).where(
            Memory.scope == _scope(current),
            Memory.key == LAYOUT_KEY,
        )
    )
    if memory is None:
        return DEFAULT_LAYOUT
    try:
        return LayoutConfig.model_validate(memory.value)
    except Exception:
        return DEFAULT_LAYOUT


@router.put("", response_model=LayoutConfig)
def put_layout(
    payload: LayoutConfig,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LayoutConfig:
    memory = db.scalar(
        select(Memory).where(
            Memory.scope == _scope(current),
            Memory.key == LAYOUT_KEY,
        )
    )
    value = payload.model_dump()
    if memory is None:
        db.add(
            Memory(
                scope=_scope(current),
                key=LAYOUT_KEY,
                value=value,
            )
        )
    else:
        memory.value = value
        memory.updated_at = utcnow_iso()
    db.commit()
    return payload
