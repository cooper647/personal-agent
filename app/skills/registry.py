"""Skill registry: scan SKILL.md, match dynamically, execute built-ins."""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select

from app.config import Settings
from app.core.gateway import BudgetExceeded, LLMGateway
from app.database import SessionLocal
from app.models import SkillRecord, utcnow_iso
from app.rag.embeddings import cosine, keyword_score, local_embed
from app.skills.base import SkillContext

logger = logging.getLogger(__name__)


class SkillError(RuntimeError):
    pass


@dataclass
class SkillManifest:
    name: str
    description: str
    scenes: list[str]
    version: str = "1.0.0"
    source: str = "builtin"
    path: str = ""
    enabled: bool = True
    manifest: dict[str, Any] = field(default_factory=dict)
    instructions: str = ""

    def to_doc(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "scenes": self.scenes,
            "version": self.version,
            "source": self.source,
        }


def parse_skill_markdown(path: Path) -> SkillManifest | None:
    text = path.read_text(encoding="utf-8")
    if not text.lstrip().startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    try:
        meta = yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError:
        return None
    if not isinstance(meta, dict):
        return None
    name = str(meta.get("name") or path.parent.name)
    scenes = meta.get("scenes") or meta.get("scene") or []
    if isinstance(scenes, str):
        scenes = [scenes]
    return SkillManifest(
        name=name,
        description=str(meta.get("description") or "").strip(),
        scenes=[str(s) for s in scenes],
        version=str(meta.get("version") or "1.0.0"),
        source=str(meta.get("source") or ("user" if path.parent.parent == path.parents[1] else "builtin")),
        path=str(path.parent),
        manifest={k: v for k, v in meta.items() if k not in {"description", "instructions"}},
        instructions=parts[2].strip(),
    )


class SkillRegistry:
    def __init__(self, settings: Settings, gateway: LLMGateway):
        self.settings = settings
        self.gateway = gateway
        self._skills: dict[str, SkillManifest] = {}
        self._desc_cache: dict[str, list[float]] = {}

    # ------------------------------------------------------------------ scanning
    def scan(self) -> list[SkillManifest]:
        self._skills = {}
        self._desc_cache = {}
        for source, base in (
            ("builtin", self.settings.builtin_skills_dir),
            ("user", self.settings.user_skills_dir),
        ):
            if not base.exists():
                continue
            for skill_md in sorted(base.glob("*/SKILL.md")):
                manifest = parse_skill_markdown(skill_md)
                if not manifest:
                    logger.warning("invalid SKILL.md: %s", skill_md)
                    continue
                manifest.source = source
                manifest.path = str(skill_md.parent)
                if manifest.name in self._skills:
                    logger.warning(
                        "skill name collision: %s from %s skipped",
                        manifest.name,
                        source,
                    )
                    continue
                self._skills[manifest.name] = manifest
        try:
            with SessionLocal() as db:
                for record in db.scalars(select(SkillRecord)).all():
                    if record.name in self._skills:
                        self._skills[record.name].enabled = bool(record.enabled)
        except Exception:  # DB may not exist yet during first boot
            pass
        return list(self._skills.values())

    def sync_db(self) -> None:
        with SessionLocal() as db:
            for manifest in self._skills.values():
                record = db.scalar(select(SkillRecord).where(SkillRecord.name == manifest.name))
                now = utcnow_iso()
                if record is None:
                    record = SkillRecord(
                        name=manifest.name,
                        description=manifest.description,
                        scenes=manifest.scenes,
                        version=manifest.version,
                        source=manifest.source,
                        enabled=(
                            manifest.source == "builtin"
                            or self.settings.allow_user_skills
                        ),
                        manifest=manifest.manifest,
                        path=manifest.path,
                    )
                    db.add(record)
                else:
                    record.description = manifest.description
                    record.scenes = manifest.scenes
                    record.version = manifest.version
                    record.source = manifest.source
                    record.manifest = manifest.manifest
                    record.path = manifest.path
                    record.updated_at = now
                    if manifest.source == "user" and not self.settings.allow_user_skills:
                        record.enabled = False
            known = set(self._skills)
            for record in db.scalars(select(SkillRecord)).all():
                if record.name not in known:
                    db.delete(record)
            db.commit()

    # ------------------------------------------------------------------ selection
    def list(self) -> list[SkillManifest]:
        return list(self._skills.values())

    def get(self, name: str) -> SkillManifest | None:
        return self._skills.get(name)

    def select(
        self,
        text: str,
        scene: str,
        top_k: int = 4,
        task_id: str | None = None,
    ) -> list[SkillManifest]:
        candidates = [
            skill
            for skill in self._skills.values()
            if skill.enabled
            and skill.manifest.get("role") not in {"planner", "extension"}
            and (
                not skill.scenes
                or scene in skill.scenes
                or "system" in skill.scenes
                or "*" in skill.scenes
            )
        ]
        if not candidates:
            return []
        missing = [skill for skill in candidates if skill.name not in self._desc_cache]
        if missing:
            vectors = self._embed(
                [text, *[f"{skill.name} {skill.description}" for skill in missing]],
                task_id,
            )
            query_vector = vectors[0]
            for skill, vector in zip(missing, vectors[1:]):
                self._desc_cache[skill.name] = vector
        else:
            query_vector = self._embed([text], task_id)[0]
        scored: list[tuple[float, SkillManifest]] = []
        for skill in candidates:
            vector = self._desc_cache.get(skill.name) or local_embed(
                f"{skill.name} {skill.description}", self.settings.embedding.dim
            )
            score = 0.55 * cosine(query_vector, vector) + 0.45 * keyword_score(
                text, f"{skill.name} {skill.description}"
            )
            scored.append((score, skill))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [skill for _score, skill in scored[: max(1, top_k)]]

    def _embed(self, texts: list[str], task_id: str | None = None) -> list[list[float]]:
        try:
            vectors = self.gateway.embed(texts, task_id=task_id, agent="技能匹配")
            if len(vectors) == len(texts) and vectors:
                return vectors
        except BudgetExceeded:
            raise
        except Exception:  # noqa: BLE001 - fall back to local lexical vectors
            logger.warning("skill embedding failed, using local fallback", exc_info=True)
        return [local_embed(text, self.settings.embedding.dim) for text in texts]

    # ------------------------------------------------------------------ execution
    def execute(
        self,
        name: str,
        draft: dict[str, Any],
        context: SkillContext,
    ) -> list[dict[str, Any]]:
        skill = self.get(name)
        if skill is None:
            raise SkillError(f"技能不存在：{name}")
        if not skill.enabled:
            raise SkillError(f"技能未启用：{name}")
        if skill.source == "user":
            if not self.settings.allow_user_skills:
                raise SkillError("用户技能执行未开启（AGENT_ALLOW_USER_SKILLS=false）")
            from app.skills.runner import run_user_skill

            return run_user_skill(Path(skill.path), draft, context)
        module = importlib.import_module(f"app.skills.builtin.{skill.name}.skill")
        run = getattr(module, "run", None)
        if run is None:
            raise SkillError(f"技能没有 run() 入口：{name}")
        return list(run(draft, context))
