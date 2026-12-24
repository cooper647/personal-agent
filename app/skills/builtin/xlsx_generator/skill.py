from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.skills.base import SkillContext
from app.skills.builtin._common import (
    artifact,
    brand_color,
    normalize_sections,
    preview_text,
    safe_stem,
    unique_path,
)

INK = "1A1A1A"
PAPER = "F7F4EC"
LIGHT = "EFEADF"
LINE = "D8D1C3"

_THIN = Side(style="thin", color=LINE)
BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _sheet_name(name: str, used: set[str]) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]", "_", name).strip() or "Sheet"
    cleaned = cleaned[:31]
    candidate = cleaned
    index = 2
    while candidate in used:
        suffix = f" {index}"
        candidate = cleaned[: 31 - len(suffix)] + suffix
        index += 1
    used.add(candidate)
    return candidate


def _style_header(cell) -> None:
    cell.fill = PatternFill("solid", fgColor=INK)
    cell.font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
    cell.alignment = Alignment(vertical="center", wrap_text=True)
    cell.border = BORDER


def _style_body(cell, shaded: bool) -> None:
    cell.fill = PatternFill("solid", fgColor=LIGHT if shaded else PAPER)
    cell.font = Font(name="微软雅黑", size=10, color=INK)
    cell.alignment = Alignment(vertical="top", wrap_text=True)
    cell.border = BORDER


def _set_text(cell, value: Any) -> None:
    """Write a string cell without letting Excel treat it as a formula."""
    cell.value = str(value)
    cell.data_type = "s"


def _auto_width(worksheet, max_width: int = 42) -> None:
    for column_cells in worksheet.columns:
        length = 0
        letter = get_column_letter(column_cells[0].column)
        for cell in column_cells:
            value = "" if cell.value is None else str(cell.value)
            length = max(length, len(value))
        worksheet.column_dimensions[letter].width = min(max(12, length * 1.6), max_width)


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    sections = normalize_sections(draft)
    title = str(draft.get("title") or "未命名表格")
    workbook = Workbook()
    default = workbook.active
    default.title = "大纲"
    used = {"大纲"}

    outline = default
    _set_text(outline["A1"], "章节")
    _set_text(outline["B1"], "要点 / 摘要")
    _set_text(outline["C1"], "含表格")
    for cell in outline[1]:
        _style_header(cell)
    for row_index, section in enumerate(sections, start=2):
        _set_text(outline.cell(row=row_index, column=1), section["heading"])
        summary = "；".join(section["bullets"][:4]) or "；".join(section["paragraphs"][:2])
        _set_text(outline.cell(row=row_index, column=2), summary[:500])
        _set_text(
            outline.cell(row=row_index, column=3),
            "是" if section.get("table") else "否",
        )
        for column in range(1, 4):
            _style_body(outline.cell(row=row_index, column=column), row_index % 2 == 0)
    outline.freeze_panes = "A2"
    outline.row_dimensions[1].height = 22
    _auto_width(outline)

    for section in sections:
        table_data = section.get("table")
        if not table_data:
            continue
        worksheet = workbook.create_sheet(_sheet_name(section["heading"], used))
        headers = table_data["headers"]
        rows = table_data["rows"]
        for col, header in enumerate(headers, start=1):
            cell = worksheet.cell(row=1, column=col)
            _set_text(cell, header)
            _style_header(cell)
        for row_index, row in enumerate(rows, start=2):
            for col, value in enumerate(row, start=1):
                cell = worksheet.cell(row=row_index, column=col)
                _set_text(cell, value)
                _style_body(cell, row_index % 2 == 1)
        worksheet.freeze_panes = "A2"
        worksheet.row_dimensions[1].height = 22
        _auto_width(worksheet)

    workbook.properties.title = title
    workbook.properties.creator = "Zode-Agent"
    path = unique_path(ctx.outputs, safe_stem(title), ".xlsx")
    workbook.save(str(path))
    return [
        artifact(
            path,
            kind="spreadsheet",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            preview=preview_text(draft),
        )
    ]
