from __future__ import annotations

from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, normalize_sections, safe_stem, unique_path

ACTION_WORDS = ("负责", "待办", "行动", "下一步", "计划", "截止", "owner", "action", "todo", "follow")


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名会议")
    summary = str(draft.get("summary") or "")
    sections = normalize_sections(draft)
    actions: list[str] = []
    for section in sections:
        for bullet in section["bullets"]:
            if any(word.lower() in bullet.lower() for word in ACTION_WORDS):
                actions.append(bullet)
        for paragraph in section["paragraphs"]:
            if any(word.lower() in paragraph.lower() for word in ACTION_WORDS):
                actions.append(paragraph[:300])

    lines = [f"# 会议纪要：{title}", "", "## 结论", "", summary or "（草稿未提供结论。）"]
    lines += ["", "## 讨论要点", ""]
    for section in sections:
        lines += [f"### {section['heading']}", ""]
        for paragraph in section["paragraphs"]:
            lines += [paragraph, ""]
        for bullet in section["bullets"]:
            lines.append(f"- {bullet}")
        lines.append("")
    lines += ["## 行动项", ""]
    if actions:
        for index, action in enumerate(dict.fromkeys(actions), start=1):
            lines.append(f"{index}. {action}（负责人/截止时间待确认）")
    else:
        lines.append("草稿中没有识别到明确的行动项；请补充负责人、动作和截止时间。")
    lines += ["", "## 待确认 / 风险", ""]
    lines += [
        "- 负责人和截止时间是否已确认？",
        "- 依赖项和阻塞项是否已记录？",
        "- 下次同步时间是否需要约定？",
    ]

    path = unique_path(ctx.outputs, f"会议纪要-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="meeting_notes",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
