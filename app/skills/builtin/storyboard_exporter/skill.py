from __future__ import annotations

from pathlib import Path
from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, safe_stem, unique_path
from app.skills.builtin.docx_generator.skill import build_docx_document


def _cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(_cell(h) for h in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_cell(cell) for cell in row) + " |")
    return "\n".join(lines)


def _markdown(draft: dict[str, Any]) -> str:
    title = str(draft.get("title") or "未命名短剧")
    logline = str(draft.get("logline") or "")
    theme = str(draft.get("theme") or "")
    lines = [f"# {title}", ""]
    if logline:
        lines += [f"> {logline}", ""]
    if theme:
        lines += [f"**主题**：{theme}", ""]
    characters = draft.get("characters") or []
    if characters:
        lines += ["## 角色设定", ""]
        lines.append(
            _table(
                ["角色", "身份", "外形锚点", "动机"],
                [
                    [
                        item.get("name"),
                        item.get("role"),
                        item.get("appearance"),
                        item.get("motivation"),
                    ]
                    for item in characters
                    if isinstance(item, dict)
                ],
            )
        )
        lines.append("")
    scenes = draft.get("scenes") or []
    if scenes:
        lines += ["## 分镜", ""]
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            lines += [
                f"### 第 {scene.get('scene_no', '?')} 场 · {scene.get('location', '')} · {scene.get('time', '')}",
                "",
            ]
            if scene.get("summary"):
                lines += [str(scene["summary"]), ""]
            shots = scene.get("shots") or []
            if shots:
                lines.append(
                    _table(
                        ["镜头", "时长", "画面", "台词", "运镜"],
                        [
                            [
                                shot.get("shot_no"),
                                shot.get("duration"),
                                shot.get("visual"),
                                shot.get("dialogue"),
                                shot.get("camera"),
                            ]
                            for shot in shots
                            if isinstance(shot, dict)
                        ],
                    )
                )
                lines.append("")
    prompts = draft.get("prompts") or []
    if prompts:
        lines += ["## 生成提示词", ""]
        lines += [f"{index}. {prompt}" for index, prompt in enumerate(prompts, 1)]
        lines.append("")
    notes = draft.get("production_notes") or []
    if notes:
        lines += ["## 制作备注", ""]
        lines += [f"- {note}" for note in notes]
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _sections(draft: dict[str, Any]) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    if draft.get("logline") or draft.get("theme"):
        sections.append(
            {
                "heading": "故事梗概",
                "paragraphs": [
                    str(draft.get("logline") or ""),
                    f"主题：{draft.get('theme')}" if draft.get("theme") else "",
                ],
                "bullets": [],
                "table": None,
            }
        )
    characters = [item for item in (draft.get("characters") or []) if isinstance(item, dict)]
    if characters:
        sections.append(
            {
                "heading": "角色设定",
                "paragraphs": [],
                "bullets": [],
                "table": {
                    "headers": ["角色", "身份", "外形锚点", "动机"],
                    "rows": [
                        [
                            item.get("name", ""),
                            item.get("role", ""),
                            item.get("appearance", ""),
                            item.get("motivation", ""),
                        ]
                        for item in characters
                    ],
                },
            }
        )
    for scene in draft.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        shots = [shot for shot in (scene.get("shots") or []) if isinstance(shot, dict)]
        sections.append(
            {
                "heading": f"第 {scene.get('scene_no', '?')} 场 · {scene.get('location', '')} · {scene.get('time', '')}",
                "paragraphs": [str(scene.get("summary") or "")],
                "bullets": [],
                "table": (
                    {
                        "headers": ["镜头", "时长", "画面", "台词", "运镜"],
                        "rows": [
                            [
                                shot.get("shot_no", ""),
                                shot.get("duration", ""),
                                shot.get("visual", ""),
                                shot.get("dialogue", ""),
                                shot.get("camera", ""),
                            ]
                            for shot in shots
                        ],
                    }
                    if shots
                    else None
                ),
            }
        )
    if draft.get("prompts"):
        sections.append(
            {
                "heading": "生成提示词",
                "paragraphs": [],
                "bullets": [str(item) for item in draft["prompts"]],
                "table": None,
            }
        )
    if draft.get("production_notes"):
        sections.append(
            {
                "heading": "制作备注",
                "paragraphs": [],
                "bullets": [str(item) for item in draft["production_notes"]],
                "table": None,
            }
        )
    return sections


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名短剧")
    stem = safe_stem(title, "短剧")
    markdown_path = unique_path(ctx.outputs, f"{stem}_分镜", ".md")
    markdown_path.write_text(_markdown(draft), encoding="utf-8")

    docx_path = unique_path(ctx.outputs, f"{stem}_分镜", ".docx")
    build_docx_document(
        title=f"{title} · 分镜脚本",
        subtitle=str(draft.get("theme") or "短剧分镜"),
        summary=str(draft.get("logline") or ""),
        sections=_sections(draft),
        path=docx_path,
        scene_label="AIGC 短剧场景",
    )

    preview_lines = [title, str(draft.get("logline") or "")]
    for scene in draft.get("scenes") or []:
        if isinstance(scene, dict):
            preview_lines.append(
                f"第 {scene.get('scene_no', '?')} 场 · {scene.get('location', '')} · {scene.get('time', '')}"
            )
    preview = "\n".join(preview_lines)[:1800]
    return [
        artifact(
            markdown_path,
            kind="storyboard",
            mime="text/markdown; charset=utf-8",
            preview=preview,
        ),
        artifact(
            docx_path,
            kind="document",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            preview=preview,
        ),
    ]
