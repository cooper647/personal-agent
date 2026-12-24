from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, normalize_sections, preview_text, safe_stem, unique_path

HEADER_FILL = PatternFill("solid", fgColor="F2F2F7")
HEADER_FONT = Font(bold=True, color="1D1D1F")
TITLE_FONT = Font(bold=True, size=16, color="1D1D1F")


def _sheet_name(name: str, used: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\]", "", name).strip()[:28] or "数据"
    candidate = base
    index = 2
    while candidate in used:
        candidate = f"{base[:25]}-{index}"
        index += 1
    used.add(candidate)
    return candidate


def _write_rows(ws, rows: list[list[str]], start_row: int = 1) -> None:
    for row_index, row in enumerate(rows, start=start_row):
        for col_index, value in enumerate(row, start=1):
            cell = ws.cell(row=row_index, column=col_index)
            cell.value = str(value)
            cell.data_type = "s"
            if row_index == start_row:
                cell.fill = HEADER_FILL
                cell.font = HEADER_FONT
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            else:
                cell.alignment = Alignment(vertical="top", wrap_text=True)


def _auto_width(ws, max_width: int = 42) -> None:
    for column_cells in ws.columns:
        letter = get_column_letter(column_cells[0].column)
        length = max(
            (len("" if cell.value is None else str(cell.value)) for cell in column_cells),
            default=0,
        )
        ws.column_dimensions[letter].width = min(max(12, length * 1.6), max_width)


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名分析")
    subtitle = str(draft.get("subtitle") or "")
    summary = str(draft.get("summary") or "")
    sections = normalize_sections(draft)

    workbook = Workbook()
    overview = workbook.active
    overview.title = "概览"
    overview["A1"] = title
    overview["A1"].font = TITLE_FONT
    overview["A2"] = subtitle
    overview["A3"] = summary
    overview["A5"] = "章节"
    overview["B5"] = "要点 / 摘要"
    overview["C5"] = "含数据表"
    for cell in overview[5]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for row_index, section in enumerate(sections, start=6):
        overview.cell(row=row_index, column=1, value=section["heading"])
        summary_text = "；".join(section["bullets"][:4]) or "；".join(section["paragraphs"][:2])
        overview.cell(row=row_index, column=2, value=summary_text[:500])
        overview.cell(row=row_index, column=3, value="是" if section.get("table") else "否")
    _auto_width(overview)

    used = {"概览", "结论"}
    table_count = 0
    for section in sections:
        table = section.get("table")
        if not table:
            continue
        table_count += 1
        ws = workbook.create_sheet(_sheet_name(section["heading"], used))
        rows = [list(table.get("headers") or [])]
        rows.extend([list(row) for row in (table.get("rows") or [])])
        _write_rows(ws, rows)
        ws.freeze_panes = "A2"
        _auto_width(ws)

    if table_count == 0:
        analysis = workbook.create_sheet("分析")
        analysis["A1"] = "章节"
        analysis["B1"] = "要点"
        for cell in analysis[1]:
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for row_index, section in enumerate(sections, start=2):
            analysis.cell(row=row_index, column=1, value=section["heading"])
            bullets = "；".join(section["bullets"]) or "；".join(section["paragraphs"])
            analysis.cell(row=row_index, column=2, value=bullets[:800])
        analysis["A" + str(len(sections) + 3)] = "数据缺口"
        analysis["B" + str(len(sections) + 3)] = "草稿中没有表格数据；需要补充原始数据后再做量化分析。"
        _auto_width(analysis)

    conclusion = workbook.create_sheet("结论")
    conclusion["A1"] = "结论"
    conclusion["A1"].font = TITLE_FONT
    conclusion["A2"] = summary or "（草稿未提供摘要，请结合各章节要点阅读。）"
    row = 4
    for section in sections:
        conclusion.cell(row=row, column=1, value=section["heading"])
        conclusion.cell(row=row, column=2, value="；".join(section["bullets"][:6])[:800])
        row += 1
    _auto_width(conclusion)

    path = unique_path(ctx.outputs, f"数据分析-{safe_stem(title)}", ".xlsx")
    workbook.save(str(path))
    return [
        artifact(
            path,
            kind="spreadsheet",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            preview=preview_text(draft),
        )
    ]
