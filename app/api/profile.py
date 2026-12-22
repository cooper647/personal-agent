from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_db
from app.core.agents import get_agent_config
from app.schemas import ProfileOut, ProfileUpdate
from app.services.profile import get_profile, update_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
def read_profile(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    return ProfileOut(**get_profile(current.owner_id, db))


@router.put("", response_model=ProfileOut)
def write_profile(
    payload: ProfileUpdate,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileOut:
    data = payload.model_dump(exclude_unset=True)
    if data.get("default_scene") and data["default_scene"] not in get_agent_config().scenes:
        raise HTTPException(status_code=400, detail="默认场景不存在")
    values = {key: value for key, value in data.items() if value is not None}
    return ProfileOut(**update_profile(current.owner_id, values, db))
