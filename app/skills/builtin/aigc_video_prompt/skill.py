from __future__ import annotations

from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, safe_stem, unique_path


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名视频")
    logline = str(draft.get("logline") or "")
    characters = draft.get("characters") or []
    scenes = draft.get("scenes") or []

    lines = [f"# 视频提示词：{title}"]
    if logline:
        lines += ["", f"> {logline}"]
    lines += ["", "## 角色/场景锁定", ""]
    if characters:
        for character in characters:
            if isinstance(character, dict):
                lines.append(
                    f"- {character.get('name', '角色')}：{character.get('appearance', '')}"
                )
    else:
        lines.append("（草稿未提供角色外形锚点。）")
    lines += ["", "## 镜头提示词", ""]
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        lines += [f"### 场景 {scene.get('scene_no', '?')} · {scene.get('location', '')}", ""]
        for shot in scene.get("shots") or []:
            if not isinstance(shot, dict):
                continue
            shot_no = shot.get("shot_no", "?")
            visual = str(shot.get("visual") or "")
            camera = str(shot.get("camera") or "")
            duration = str(shot.get("duration") or "")
            dialogue = str(shot.get("dialogue") or "")
            lines += [f"#### SHOT-{shot_no}", ""]
            if visual:
                lines.append(f"- 画面：{visual}")
            if camera:
                lines.append(f"- 景别/运镜：{camera}")
            if duration:
                lines.append(f"- 时长：{duration}")
            if dialogue:
                lines.append(f"- 台词/声音：{dialogue}")
            prompt_parts = [part for part in (visual, camera) if part]
            if prompt_parts:
                lines += ["", f"**可复制提示词**：{'，'.join(prompt_parts)}", ""]
    if draft.get("prompts"):
        lines += ["## 补充提示词", ""]
        for prompt in draft["prompts"]:
            lines.append(f"- {prompt}")
    if draft.get("production_notes"):
        lines += ["", "## 制作注意", ""]
        for note in draft["production_notes"]:
            lines.append(f"- {note}")

    path = unique_path(ctx.outputs, f"视频提示词-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="prompt_sheet",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
