from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.skills.base import SkillContext
from app.skills.builtin._common import (
    artifact,
    brand_color,
    normalize_sections,
    preview_text,
    safe_stem,
    unique_path,
)

INK = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x6B, 0x66, 0x5C)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _set_east_asian(run, font_name: str) -> None:
    run.font.name = font_name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font_name)


def _style_font(style, font_name: str, size: float, bold: bool | None = None, color: RGBColor | None = None) -> None:
    style.font.name = font_name
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if color is not None:
        style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), font_name)


def _add_bottom_border(paragraph, color: str = "C8452D", size: int = 12) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "8")
    bottom.set(qn("w:color"), color.lstrip("#"))
    borders.append(bottom)
    ppr.append(borders)


def _shade_cell(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), hex_color.lstrip("#"))
    tc_pr.append(shading)


def _repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def _add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(end)


def build_docx_document(
    title: str,
    subtitle: str,
    summary: str,
    sections: list[dict[str, Any]],
    path: Path,
    scene_label: str = "办公场景",
    accent: str = "#C8452D",
) -> Path:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)
    section.different_first_page_header_footer = True

    _style_font(doc.styles["Normal"], "微软雅黑", 10.5, color=INK)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.5
    doc.styles["Normal"].paragraph_format.space_after = Pt(6)
    _style_font(doc.styles["Heading 1"], "黑体", 18, bold=True, color=INK)
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(18)
    doc.styles["Heading 1"].paragraph_format.space_after = Pt(8)
    _style_font(doc.styles["Heading 2"], "黑体", 14, bold=True, color=INK)
    _style_font(doc.styles["List Bullet"], "微软雅黑", 10.5, color=INK)
    doc.styles["List Bullet"].paragraph_format.line_spacing = 1.4

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header_run = header.add_run(f"Zode-Agent · {scene_label}")
    _set_east_asian(header_run, "微软雅黑")
    header_run.font.size = Pt(8)
    header_run.font.color.rgb = MUTED

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run("由 Zode-Agent 平台生成 · 第 ")
    _set_east_asian(footer_run, "微软雅黑")
    footer_run.font.size = Pt(8)
    footer_run.font.color.rgb = MUTED
    _add_page_number(footer)
    footer_tail = footer.add_run(" 页")
    _set_east_asian(footer_tail, "微软雅黑")
    footer_tail.font.size = Pt(8)
    footer_tail.font.color.rgb = MUTED

    # Cover
    label = doc.add_paragraph()
    label.paragraph_format.space_before = Pt(150)
    label_run = label.add_run(f"PERSONAL AGENT STUDIO / {scene_label}")
    _set_east_asian(label_run, "微软雅黑")
    label_run.font.size = Pt(9)
    label_run.font.bold = True
    label_run.font.color.rgb = RGBColor.from_string(accent.lstrip("#"))

    title_paragraph = doc.add_paragraph()
    title_paragraph.paragraph_format.space_before = Pt(18)
    title_run = title_paragraph.add_run(title)
    _set_east_asian(title_run, "黑体")
    title_run.font.size = Pt(30)
    title_run.font.bold = True
    title_run.font.color.rgb = INK

    subtitle_paragraph = doc.add_paragraph()
    subtitle_run = subtitle_paragraph.add_run(subtitle or "")
    _set_east_asian(subtitle_run, "微软雅黑")
    subtitle_run.font.size = Pt(13)
    subtitle_run.font.color.rgb = MUTED

    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(20)
    _add_bottom_border(rule, accent, 18)

    if summary:
        summary_paragraph = doc.add_paragraph()
        summary_paragraph.paragraph_format.space_before = Pt(24)
        summary_paragraph.paragraph_format.line_spacing = 1.6
        summary_run = summary_paragraph.add_run(summary)
        _set_east_asian(summary_run, "微软雅黑")
        summary_run.font.size = Pt(11)
        summary_run.font.color.rgb = INK

    meta_paragraph = doc.add_paragraph()
    meta_paragraph.paragraph_format.space_before = Pt(60)
    meta_run = meta_paragraph.add_run(
        f"{date.today().isoformat()}  ·  由 Zode-Agent 平台生成  ·  可继续编辑"
    )
    _set_east_asian(meta_run, "微软雅黑")
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = MUTED

    doc.add_page_break()

    if summary:
        doc.add_heading("摘要", level=1)
        paragraph = doc.add_paragraph(summary)
        paragraph.paragraph_format.first_line_indent = Pt(21)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for section_data in sections:
        doc.add_heading(section_data["heading"], level=1)
        for text in section_data["paragraphs"]:
            paragraph = doc.add_paragraph(text)
            paragraph.paragraph_format.first_line_indent = Pt(21)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for bullet in section_data["bullets"]:
            paragraph = doc.add_paragraph(bullet, style="List Bullet")
            paragraph.paragraph_format.space_after = Pt(3)
        table_data = section_data.get("table")
        if table_data:
            headers = table_data["headers"]
            rows = table_data["rows"]
            table = doc.add_table(rows=1, cols=len(headers))
            table.style = "Table Grid"
            table.alignment = 1
            header_cells = table.rows[0].cells
            for index, header_text in enumerate(headers):
                cell = header_cells[index]
                cell.text = ""
                run = cell.paragraphs[0].add_run(header_text)
                _set_east_asian(run, "微软雅黑")
                run.font.bold = True
                run.font.size = Pt(9)
                run.font.color.rgb = WHITE
                _shade_cell(cell, "1A1A1A")
            _repeat_header(table.rows[0])
            for row_index, row_values in enumerate(rows):
                cells = table.add_row().cells
                for col_index, value in enumerate(row_values):
                    cell = cells[col_index]
                    cell.text = ""
                    run = cell.paragraphs[0].add_run(value)
                    _set_east_asian(run, "微软雅黑")
                    run.font.size = Pt(9)
                    if row_index % 2 == 1:
                        _shade_cell(cell, "F3EFE6")

    if not sections:
        doc.add_paragraph("暂无内容。")

    doc.core_properties.title = title
    doc.core_properties.author = "Zode-Agent"
    doc.core_properties.subject = subtitle
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    sections = normalize_sections(draft)
    title = str(draft.get("title") or "未命名文档")
    subtitle = str(draft.get("subtitle") or "")
    summary = str(draft.get("summary") or "")
    path = unique_path(ctx.outputs, safe_stem(title), ".docx")
    build_docx_document(
        title=title,
        subtitle=subtitle,
        summary=summary,
        sections=sections,
        path=path,
        scene_label="办公场景",
        accent=brand_color(draft),
    )
    return [
        artifact(
            path,
            kind="document",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            preview=preview_text(draft),
        )
    ]
