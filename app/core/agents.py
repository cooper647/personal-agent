"""Load scene / expert / reviewer declarations from config/agents.yaml."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings


@dataclass(frozen=True)
class AgentSpec:
    name: str
    tier: str = "main"
    persona: str = ""
    focus: str = ""
    role: str = ""


@dataclass(frozen=True)
class SceneSpec:
    id: str
    label: str
    code: str = ""
    tagline: str = ""
    description: str = ""
    examples: tuple[str, ...] = ()
    main: AgentSpec = field(default_factory=lambda: AgentSpec(name="主笔"))
    reviewers: tuple[AgentSpec, ...] = ()
    skills: tuple[str, ...] = ()
    skip_review_below_chars: int | None = None
    contract: str = "general"
    custom: bool = False

    def to_info(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "tagline": self.tagline,
            "description": self.description,
            "examples": list(self.examples),
            "main_name": self.main.name,
            "reviewers": [r.name for r in self.reviewers],
            "skills": list(self.skills),
            "contract": self.contract,
            "custom": self.custom,
        }


class AgentConfig:
    def __init__(self, path: Path):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        self.app = raw.get("app") or {}
        self.scenes: dict[str, SceneSpec] = {}
        for scene_id, data in (raw.get("scenes") or {}).items():
            main_raw = data.get("main") or {}
            main = AgentSpec(
                name=main_raw.get("name") or "主笔",
                tier=main_raw.get("tier") or "main",
                persona=main_raw.get("persona") or "",
            )
            reviewers = tuple(
                AgentSpec(
                    name=item.get("name") or "评审",
                    tier=item.get("tier") or "aux",
                    focus=item.get("focus") or "",
                    role=item.get("role") or "reviewer",
                )
                for item in (data.get("reviewers") or [])
            )
            self.scenes[scene_id] = SceneSpec(
                id=scene_id,
                label=data.get("label") or scene_id,
                code=str(data.get("code") or ""),
                tagline=data.get("tagline") or "",
                description=data.get("description") or "",
                examples=tuple(data.get("examples") or ()),
                main=main,
                reviewers=reviewers,
                skills=tuple(data.get("skills") or ()),
                skip_review_below_chars=(
                    int(data["skip_review_below_chars"])
                    if data.get("skip_review_below_chars") is not None
                    else None
                ),
                contract=str(data.get("contract") or scene_id),
            )

    def get(self, scene: str) -> SceneSpec:
        if scene not in self.scenes:
            return self.scenes["general"]
        return self.scenes[scene]

    def list(self) -> list[SceneSpec]:
        return list(self.scenes.values())


@lru_cache(maxsize=1)
def get_agent_config() -> AgentConfig:
    settings = get_settings()
    config = AgentConfig(settings.agents_config_path)
    # Custom scenes live in the database so the UI can add/edit them without
    # touching config/agents.yaml.  Built-in ids always win.
    try:
        from sqlalchemy import select

        from app.database import SessionLocal
        from app.models import SceneRecord

        with SessionLocal() as db:
            for record in db.scalars(
                select(SceneRecord).order_by(SceneRecord.created_at)
            ).all():
                if record.id in config.scenes:
                    continue
                reviewers = tuple(
                    AgentSpec(
                        name=item.get("name") or "评审",
                        tier=item.get("tier") or "aux",
                        focus=item.get("focus") or "",
                        role=item.get("role") or "reviewer",
                    )
                    for item in (record.reviewers or [])
                    if isinstance(item, dict)
                )
                config.scenes[record.id] = SceneSpec(
                    id=record.id,
                    label=record.label or record.id,
                    code=record.code or "",
                    tagline=record.tagline or "",
                    description=record.description or "",
                    examples=tuple(record.examples or ()),
                    main=AgentSpec(
                        name=record.main_name or "主笔",
                        tier=record.main_tier or "main",
                        persona=record.main_persona or "",
                    ),
                    reviewers=reviewers,
                    skills=tuple(record.skills or ()),
                    skip_review_below_chars=record.skip_review_below_chars,
                    contract=record.contract or "general",
                    custom=True,
                )
    except Exception:
        # DB may not be initialised yet (e.g. import-time tooling).
        pass
    return config


def reload_agent_config() -> AgentConfig:
    get_agent_config.cache_clear()
    return get_agent_config()
