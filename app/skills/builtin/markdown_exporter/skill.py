from __future__ import annotations

from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._common import (
    artifact,
    normalize_sections,
    preview_text,
    safe_stem,
    unique_path,
)


def _render(draft: dict[str, Any]) -> str:
    lines = [f"# {draft.get('title') or '未命名任务'}", ""]
    if draft.get("summary"):
        lines += [f"> {draft['summary']}", ""]
    for section in normalize_sections(draft):
        lines += [f"## {section['heading']}", ""]
        for paragraph in section["paragraphs"]:
            lines += [paragraph, ""]
        for bullet in section["bullets"]:
            lines.append(f"- {bullet}")
        if section["bullets"]:
            lines.append("")
        table = section.get("table")
        if table:
            lines.append("| " + " | ".join(table["headers"]) + " |")
            lines.append("| " + " | ".join("---" for _ in table["headers"]) + " |")
            for row in table["rows"]:
                lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名任务")
    path = unique_path(ctx.outputs, safe_stem(title, "交付"), ".md")
    path.write_text(_render(draft), encoding="utf-8")
    return [
        artifact(
            path,
            kind="markdown",
            mime="text/markdown; charset=utf-8",
            preview=preview_text(draft),
        )
    ]
