from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import get_settings
from app.core.agents import get_agent_config
from app.core.orchestrator import Orchestrator
from app.database import SessionLocal
from app.models import Task, new_id
from app.services.runtime import get_gateway, get_knowledge
from app.skills.registry import SkillManifest


class FakeRegistry:
    def __init__(self, skills: dict[str, SkillManifest]):
        self.skills = skills
        self.calls: list[str] = []

    def get(self, name: str) -> SkillManifest | None:
        return self.skills.get(name)

    def list(self) -> list[SkillManifest]:
        return list(self.skills.values())

    def execute(self, name: str, draft: dict[str, Any], context) -> list[dict[str, Any]]:
        self.calls.append(name)
        path = context.outputs / f"{name}.txt"
        path.write_text("ok", encoding="utf-8")
        return [
            {
                "name": path.name,
                "kind": "file",
                "mime": "text/plain",
                "path": str(path),
                "preview": "ok",
            }
        ]


def _manifest(name: str, *, source: str = "builtin", enabled: bool = True) -> SkillManifest:
    return SkillManifest(
        name=name,
        description=f"{name} skill",
        scenes=["office"],
        source=source,
        enabled=enabled,
        path="",
    )


def _task() -> Task:
    task = Task(
        id=new_id(),
        prompt="测试任务",
        title="测试任务",
        status="running",
        params={},
    )
    with SessionLocal() as db:
        db.add(task)
        db.commit()
    return task


def test_user_skill_runs_as_extension_after_primary():
    registry = FakeRegistry(
        {
            "pptx_generator": _manifest("pptx_generator"),
            "user_extra": _manifest("user_extra", source="user"),
        }
    )
    orchestrator = Orchestrator(
        settings=get_settings(),
        gateway=get_gateway(),
        registry=registry,
        knowledge=get_knowledge(),
    )
    task = _task()
    scene = get_agent_config().get("office")
    selected = [registry.get("user_extra")]
    records = orchestrator._deliver(
        task,
        scene,
        {"title": "测试", "format": "pptx", "sections": []},
        selected,
        [],
        {},
    )
    assert registry.calls == ["pptx_generator", "user_extra"]
    assert len(records) == 2
    assert {record.name for record in records} == {"pptx_generator.txt", "user_extra.txt"}


def test_disabled_primary_skill_falls_back_to_enabled_scene_skill():
    registry = FakeRegistry(
        {
            "pptx_generator": _manifest("pptx_generator", enabled=False),
            "docx_generator": _manifest("docx_generator"),
        }
    )
    orchestrator = Orchestrator(
        settings=get_settings(),
        gateway=get_gateway(),
        registry=registry,
        knowledge=get_knowledge(),
    )
    name = orchestrator._skill_for("office", {"format": "pptx"}, [])
    assert name == "docx_generator"
