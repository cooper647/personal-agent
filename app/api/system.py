from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_db
from app.config import get_settings
from app.core.agents import get_agent_config
from app.models import Memory, User, utcnow_iso
from app.schemas import (
    ConfigOut,
    DashboardOut,
    MeOut,
    MemoryOut,
    MemoryUpsert,
    SceneInfo,
)
from app.services.analytics import build_dashboard

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "demo_mode": settings.demo_mode,
        "provider": settings.provider_label,
    }


@router.get("/config", response_model=ConfigOut)
def config(db: Session = Depends(get_db)) -> ConfigOut:
    settings = get_settings()
    scenes = [SceneInfo(**scene.to_info()) for scene in get_agent_config().list()]
    has_users = bool(db.scalar(select(func.count(User.id))) or 0)
    return ConfigOut(
        app_name=settings.app_name,
        tagline=settings.tagline,
        demo_mode=settings.demo_mode,
        provider=settings.provider_label,
        currency=settings.currency,
        max_review_rounds=settings.max_review_rounds,
        review_threshold=settings.review_threshold,
        review_default=settings.review_default,
        max_task_tokens=settings.max_task_tokens,
        allow_user_skills=settings.allow_user_skills,
        api_token_required=bool(settings.api_token) or has_users,
        team_mode=has_users,
        scenes=scenes,
    )


@router.get("/me", response_model=MeOut)
def me(current: CurrentUser = Depends(get_current_user)) -> MeOut:
    return MeOut(
        id=current.id,
        name=current.name,
        role=current.role,
        owner_id=current.owner_id,
        daily_token_quota=current.daily_token_quota,
        is_admin=current.is_admin,
    )


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(current: CurrentUser = Depends(get_current_user)) -> DashboardOut:
    return build_dashboard(owner_id=current.owner_id)


def _memory_scope(current: CurrentUser, requested: str | None = None) -> str:
    if current.owner_id:
        return f"user:{current.owner_id}"
    return requested or "user"


@router.get("/memory", response_model=list[MemoryOut])
def list_memory(
    scope: str | None = Query(default=None),
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Memory]:
    query = select(Memory).order_by(Memory.scope, Memory.key)
    resolved = _memory_scope(current, scope)
    if current.owner_id or scope:
        query = query.where(Memory.scope == resolved)
    return list(db.scalars(query).all())


@router.put("/memory", response_model=MemoryOut)
def upsert_memory(
    payload: MemoryUpsert,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Memory:
    scope = _memory_scope(current, payload.scope)
    existing = db.scalar(
        select(Memory).where(
            Memory.scope == scope,
            Memory.key == payload.key,
        )
    )
    if existing:
        existing.value = payload.value
        existing.updated_at = utcnow_iso()
        db.commit()
        db.refresh(existing)
        return existing
    memory = Memory(scope=scope, key=payload.key, value=payload.value)
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


@router.delete("/memory/{key}", status_code=204)
def delete_memory(
    key: str,
    scope: str = Query(default="user"),
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    resolved = _memory_scope(current, scope)
    memory = db.scalar(
        select(Memory).where(Memory.scope == resolved, Memory.key == key)
    )
    if memory is None:
        raise HTTPException(status_code=404, detail="偏好不存在")
    db.delete(memory)
    db.commit()
