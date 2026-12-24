from __future__ import annotations

from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, safe_stem, unique_path


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名剧本")
    logline = str(draft.get("logline") or "")
    characters = draft.get("characters") or []
    scenes = draft.get("scenes") or []

    lines = [f"# {title}"]
    if logline:
        lines += ["", f"> {logline}"]
    if draft.get("theme"):
        lines += ["", f"主题：{draft['theme']}"]
    lines += ["", "## 人物", ""]
    if characters:
        for character in characters:
            if not isinstance(character, dict):
                continue
            name = str(character.get("name") or "未命名")
            role = str(character.get("role") or "")
            appearance = str(character.get("appearance") or "")
            motivation = str(character.get("motivation") or "")
            lines.append(f"- **{name}**（{role}）：{appearance}；动机：{motivation}")
    else:
        lines.append("（草稿未提供人物表。）")

    lines += ["", "## 剧本", ""]
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        scene_no = scene.get("scene_no", "?")
        location = str(scene.get("location") or "未指定地点")
        time_text = str(scene.get("time") or "")
        lines += [f"### 场景 {scene_no} · {location}" + (f" · {time_text}" if time_text else ""), ""]
        if scene.get("summary"):
            lines += [f"{scene['summary']}", ""]
        for shot in scene.get("shots") or []:
            if not isinstance(shot, dict):
                continue
            shot_no = shot.get("shot_no", "?")
            lines.append(f"**{shot_no}**（{shot.get('duration', '')}）")
            if shot.get("visual"):
                lines.append(f"- 画面：{shot['visual']}")
            if shot.get("dialogue"):
                lines.append(f"- 台词/声音：{shot['dialogue']}")
            if shot.get("camera"):
                lines.append(f"- 景别/运镜：{shot['camera']}")
            lines.append("")
    if draft.get("production_notes"):
        lines += ["## 制作注意", ""]
        for note in draft["production_notes"]:
            lines.append(f"- {note}")

    path = unique_path(ctx.outputs, f"剧本-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="script",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
