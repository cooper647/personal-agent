"""Skill context shared by built-in and user skills."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import Settings


@dataclass
class SkillContext:
    task_id: str
    workspace: Path
    outputs: Path
    settings: Settings
    preferences: dict[str, Any] = field(default_factory=dict)
    sources: list[dict[str, Any]] = field(default_factory=list)
    prompt: str = ""
