from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_db, require_admin
from app.core.agents import SceneSpec, get_agent_config, reload_agent_config
from app.models import SceneRecord, utcnow_iso
from app.schemas import ReviewerSpec, SceneCreate, SceneDetail, SceneUpdate

router = APIRouter(prefix="/api/scenes", tags=["scenes"])


def _to_detail(scene: SceneSpec) -> SceneDetail:
    return SceneDetail(
        id=scene.id,
        label=scene.label,
        tagline=scene.tagline,
        description=scene.description,
        examples=list(scene.examples),
        main_name=scene.main.name,
        reviewers=[reviewer.name for reviewer in scene.reviewers],
        skills=list(scene.skills),
        contract=scene.contract,
        custom=scene.custom,
        main_persona=scene.main.persona,
        main_tier=scene.main.tier,
        reviewer_specs=[
            ReviewerSpec(
                name=reviewer.name,
                role=reviewer.role or "reviewer",
                tier=reviewer.tier if reviewer.tier in {"main", "aux", "tool"} else "aux",
                focus=reviewer.focus,
            )
            for reviewer in scene.reviewers
        ],
        skip_review_below_chars=scene.skip_review_below_chars,
    )


def _reviewer_payload(reviewers: list[ReviewerSpec]) -> list[dict]:
    return [
        {
            "name": item.name,
            "role": item.role,
            "tier": item.tier,
            "focus": item.focus,
        }
        for item in reviewers
    ]


@router.get("", response_model=list[SceneDetail])
def list_scenes() -> list[SceneDetail]:
    return [_to_detail(scene) for scene in get_agent_config().list()]


@router.post("", response_model=SceneDetail, status_code=201)
def create_scene(
    payload: SceneCreate,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SceneDetail:
    existing = get_agent_config().get(payload.id)
    if payload.id in {"auto", "office", "aigc", "coding", "general"}:
        raise HTTPException(status_code=409, detail=f"场景 ID 被保留：{payload.id}")
    if existing is not None and existing.id == payload.id:
        raise HTTPException(status_code=409, detail=f"场景已存在：{payload.id}")
    record = SceneRecord(
        id=payload.id,
        label=payload.label,
        code=payload.code or f"{len(get_agent_config().scenes) + 1:02d}",
        tagline=payload.tagline,
        description=payload.description,
        examples=payload.examples,
        main_name=payload.main_name,
        main_persona=payload.main_persona,
        main_tier=payload.main_tier,
        reviewers=_reviewer_payload(payload.reviewers),
        skills=payload.skills,
        contract=payload.contract,
        skip_review_below_chars=payload.skip_review_below_chars,
    )
    db.add(record)
    db.commit()
    reload_agent_config()
    return _to_detail(get_agent_config().get(payload.id))


@router.patch("/{scene_id}", response_model=SceneDetail)
def update_scene(
    scene_id: str,
    payload: SceneUpdate,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SceneDetail:
    record = db.get(SceneRecord, scene_id)
    if record is None:
        scene = get_agent_config().get(scene_id)
        if scene is not None and scene.id == scene_id:
            raise HTTPException(status_code=400, detail="内置场景不可编辑，请新建自定义场景")
        raise HTTPException(status_code=404, detail="场景不存在")
    data = payload.model_dump(exclude_unset=True)
    if "reviewers" in data and data["reviewers"] is not None:
        data["reviewers"] = _reviewer_payload(payload.reviewers or [])
    for key, value in data.items():
        setattr(record, key, value)
    record.updated_at = utcnow_iso()
    db.commit()
    reload_agent_config()
    return _to_detail(get_agent_config().get(scene_id))


@router.delete("/{scene_id}", status_code=204)
def delete_scene(
    scene_id: str,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    record = db.get(SceneRecord, scene_id)
    if record is None:
        scene = get_agent_config().get(scene_id)
        if scene is not None and scene.id == scene_id:
            raise HTTPException(status_code=400, detail="内置场景不可删除")
        raise HTTPException(status_code=404, detail="场景不存在")
    db.delete(record)
    db.commit()
    reload_agent_config()
