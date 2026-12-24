from __future__ import annotations

from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, normalize_sections, safe_stem, unique_path


def _table_md(table: dict[str, Any]) -> list[str]:
    headers = [str(item) for item in (table.get("headers") or [])]
    rows = table.get("rows") or []
    if not headers or not rows:
        return []
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        values = [str(item).replace("|", "\\|").replace("\n", " ") for item in row]
        values = (values + [""] * len(headers))[: len(headers)]
        lines.append("| " + " | ".join(values) + " |")
    return lines


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名研究")
    subtitle = str(draft.get("subtitle") or "")
    summary = str(draft.get("summary") or "（草稿未提供摘要。）")
    sections = normalize_sections(draft)

    lines = [f"# 研究简报：{title}"]
    if subtitle:
        lines += ["", f"> {subtitle}"]
    lines += ["", "## 结论", "", summary, "", "## 研究问题", ""]
    lines.append(f"- 这份材料试图回答：{title}")
    if sections:
        lines.append("- 章节结构：" + "、".join(section["heading"] for section in sections))
    lines += ["", "## 关键发现", ""]
    for section in sections:
        lines += [f"### {section['heading']}", ""]
        for paragraph in section["paragraphs"]:
            lines += [paragraph, ""]
        for bullet in section["bullets"]:
            lines.append(f"- {bullet}")
        table = section.get("table")
        if table:
            lines += [""] + _table_md(table)
        lines.append("")
    lines += ["## 证据与数据", ""]
    table_count = sum(1 for section in sections if section.get("table"))
    if table_count:
        lines.append(f"草稿包含 {table_count} 张数据表，已在上方按章节列出。")
    else:
        lines.append("草稿未包含数据表；本简报中的结论需要补充数据或引用后才能对外使用。")
    lines += ["", "## 缺口与假设", ""]
    lines += [
        "- 草稿没有提供的数字、来源和外部事实，不要补造。",
        "- 需要在发布前核对数据口径、时间范围和来源。",
        "- 如需联网证据，请先启用联网搜索或把资料放入资料库。",
    ]
    lines += ["", "## 下一步", ""]
    lines += [
        "1. 补齐关键数据与来源。",
        "2. 对结论做一次反方检查。",
        "3. 按受众调整篇幅与表达。",
    ]

    path = unique_path(ctx.outputs, f"研究简报-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="research",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
