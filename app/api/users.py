from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_db, require_admin
from app.config import get_settings
from app.models import User
from app.schemas import ApiKeyOut, UserCreate, UserCreated, UserOut, UserUpdate
from app.services.users import create_user, rotate_user_key

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users(
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at)).all())


@router.post("", response_model=UserCreated, status_code=201)
def create_user_endpoint(
    payload: UserCreate,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserCreated:
    settings = get_settings()
    has_users = bool(db.scalar(select(func.count(User.id))) or 0)
    role = payload.role
    if not has_users and not settings.api_token:
        # The first account must be able to manage the team afterwards.
        role = "admin"
    user, api_key = create_user(
        name=payload.name,
        role=role,
        daily_token_quota=payload.daily_token_quota,
    )
    return UserCreated(user=UserOut.model_validate(user), api_key=api_key)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdate,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if payload.name is not None:
        user.name = payload.name.strip()[:120] or user.name
    if payload.role is not None:
        user.role = payload.role
    if payload.enabled is not None:
        user.enabled = payload.enabled
    if payload.daily_token_quota is not None:
        user.daily_token_quota = payload.daily_token_quota
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/rotate-key", response_model=ApiKeyOut)
def rotate_key(
    user_id: str,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ApiKeyOut:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    key = rotate_user_key(user_id)
    if key is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    return ApiKeyOut(api_key=key)


@router.delete("/{user_id}", status_code=204)
def delete_user(
    user_id: str,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    if current.id == user_id:
        raise HTTPException(status_code=400, detail="不能删除当前登录用户")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    db.delete(user)
    db.commit()
