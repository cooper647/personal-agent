"""User skill execution.

User skills are a deliberate escape hatch.  They run in a subprocess with a
reduced environment and a timeout, but this is **not** a security boundary.
Production deployments should run them in a container with no network and
resource limits (see docs/SECURITY.md and chapter 5 of the plan).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.core.jsonutil import extract_json
from app.core.security import ensure_within
from app.skills.base import SkillContext

_ALLOWED_ENV = {
    "PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "HOME",
    "USERPROFILE", "LANG", "LC_ALL", "PYTHONPATH", "PYTHONHOME",
}

_SANDBOX_ENTRY = Path(__file__).with_name("_sandbox_entry.py")


def run_user_skill(
    skill_dir: Path,
    draft: dict[str, Any],
    context: SkillContext,
) -> list[dict[str, Any]]:
    script = skill_dir / "skill.py"
    if not script.exists():
        raise RuntimeError("用户技能缺少 skill.py")
    payload = {
        "draft": draft,
        "context": {
            "task_id": context.task_id,
            "workspace": str(context.workspace),
            "outputs": str(context.outputs),
            "preferences": context.preferences,
        },
    }
    env = {key: value for key, value in os.environ.items() if key in _ALLOWED_ENV}
    env["PYTHONIOENCODING"] = "utf-8"
    env["AGENT_SKILL_OUTPUTS"] = str(context.outputs)
    env["AGENT_SKILL_WORKSPACE"] = str(context.workspace)
    process = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", str(_SANDBOX_ENTRY), str(script)],
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(context.workspace),
        env=env,
        timeout=60,
    )
    if process.returncode != 0:
        raise RuntimeError(f"用户技能执行失败：{process.stderr[-800:]}")
    try:
        artifacts = extract_json(process.stdout.strip())
    except ValueError as exc:
        raise RuntimeError(f"用户技能未输出合法 JSON：{process.stdout[-400:]}") from exc
    if not isinstance(artifacts, list):
        raise RuntimeError("用户技能输出必须是产物数组")
    normalized: list[dict[str, Any]] = []
    for item in artifacts:
        if not isinstance(item, dict) or not item.get("path"):
            raise RuntimeError("用户技能产物缺少 path")
        path = ensure_within(Path(item["path"]), context.outputs)
        normalized.append(
            {
                "name": item.get("name") or path.name,
                "kind": item.get("kind") or "file",
                "mime": item.get("mime") or "application/octet-stream",
                "path": str(path),
                "preview": item.get("preview") or "",
            }
        )
    return normalized
