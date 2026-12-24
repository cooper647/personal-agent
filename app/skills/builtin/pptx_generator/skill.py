from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from app.core.images import resolve_image
from app.skills.base import SkillContext
from app.skills.builtin._common import (
    artifact,
    brand_color,
    normalize_sections,
    preview_text,
    safe_stem,
    unique_path,
)

PAPER = "F7F4EC"
INK = "1A1A1A"
MUTED = "6B665C"
LINE = "D8D1C3"
LIGHT = "EFEADF"
TITLE_FONT = "Noto Serif SC"
BODY_FONT = "Noto Sans SC"


def _rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value.lstrip("#"))


def _background(slide, color: str) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(color)


def _rect(slide, left, top, width, height, color: str):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(color)
    shape.line.fill.background()
    return shape


def _textbox(
    slide,
    left,
    top,
    width,
    height,
    text: str = "",
    font: str = BODY_FONT,
    size: int = 16,
    color: str = INK,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
    line_spacing: float = 1.15,
):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = Inches(0.04)
    frame.margin_right = Inches(0.04)
    frame.margin_top = Inches(0.02)
    frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.TOP
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    run = paragraph.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = _rgb(color)
    return box


def _add_footer(slide, total: int, index: int, accent: str, scene_label: str) -> None:
    _rect(slide, Inches(0.8), Inches(7.02), Inches(11.7), Pt(0.8), LINE)
    _textbox(
        slide,
        Inches(0.8),
        Inches(7.1),
        Inches(5.0),
        Inches(0.25),
        f"Zode-Agent · {scene_label}",
        size=8,
        color=MUTED,
    )
    _textbox(
        slide,
        Inches(11.2),
        Inches(7.1),
        Inches(1.3),
        Inches(0.25),
        f"{index:02d} / {total:02d}",
        size=8,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
    )


def _add_bullets(
    slide,
    left,
    top,
    width,
    height,
    bullets: list[str],
    accent: str,
    font_size: int = 18,
) -> None:
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = Inches(0.04)
    frame.margin_right = Inches(0.04)
    frame.margin_top = Inches(0.02)
    frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.TOP
    first = True
    for bullet in bullets[:6]:
        paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
        first = False
        paragraph.space_after = Pt(12)
        paragraph.line_spacing = 1.25
        marker = paragraph.add_run()
        marker.text = "— "
        marker.font.name = BODY_FONT
        marker.font.size = Pt(font_size)
        marker.font.bold = True
        marker.font.color.rgb = _rgb(accent)
        run = paragraph.add_run()
        run.text = bullet[:180]
        run.font.name = BODY_FONT
        run.font.size = Pt(font_size)
        run.font.color.rgb = _rgb(INK)


def _add_image(slide, path: str, left, top, width, height):
    try:
        picture = slide.shapes.add_picture(str(path), left, top, width=width)
        if picture.height > height:
            picture._element.getparent().remove(picture._element)
            picture = slide.shapes.add_picture(str(path), left, top, height=height)
        return picture
    except Exception:  # noqa: BLE001 - an unusable image should not fail the deck
        return None


def _add_image_caption(slide, image: dict[str, Any], left, top, width) -> None:
    caption = str(image.get("caption") or "").strip()
    if not caption:
        return
    _textbox(
        slide,
        left,
        top,
        width,
        Inches(0.28),
        caption[:80],
        font=BODY_FONT,
        size=8,
        color=MUTED,
        line_spacing=1.0,
    )


def _add_table(slide, table_data: dict[str, Any], left, top, width, height, accent: str) -> None:
    headers = table_data.get("headers") or []
    rows = table_data.get("rows") or []
    if not headers or not rows:
        return
    headers = headers[:4]
    rows = [row[:4] for row in rows[:6]]
    shape = slide.shapes.add_table(
        len(rows) + 1, len(headers), left, top, width, height
    )
    table = shape.table
    column_width = int(width / len(headers))
    for column in table.columns:
        column.width = column_width
    table.rows[0].height = Inches(0.42)
    for row in list(table.rows)[1:]:
        row.height = Inches(0.38)
    for col, header in enumerate(headers):
        cell = table.cell(0, col)
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(INK)
        cell.margin_left = Inches(0.08)
        cell.margin_right = Inches(0.08)
        cell.margin_top = Inches(0.03)
        cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame = cell.text_frame
        frame.word_wrap = True
        paragraph = frame.paragraphs[0]
        run = paragraph.add_run()
        run.text = str(header)
        run.font.name = BODY_FONT
        run.font.size = Pt(11)
        run.font.bold = True
        run.font.color.rgb = _rgb("FFFFFF")
    for row_index, row in enumerate(rows):
        for col, value in enumerate(row):
            cell = table.cell(row_index + 1, col)
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(LIGHT if row_index % 2 else PAPER)
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            frame = cell.text_frame
            frame.word_wrap = True
            paragraph = frame.paragraphs[0]
            run = paragraph.add_run()
            run.text = str(value)[:80]
            run.font.name = BODY_FONT
            run.font.size = Pt(10)
            run.font.color.rgb = _rgb(INK)


def _cover(prs, draft: dict[str, Any], accent: str, scene_label: str):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, PAPER)
    _rect(slide, Inches(0.78), Inches(1.35), Inches(0.07), Inches(4.3), accent)
    _textbox(
        slide,
        Inches(1.12),
        Inches(1.18),
        Inches(10.8),
        Inches(0.35),
        f"PERSONAL AGENT STUDIO / {scene_label}",
        font=BODY_FONT,
        size=11,
        color=accent,
        bold=True,
    )
    title = str(draft.get("title") or "未命名演示")
    size = 44 if len(title) <= 18 else 38 if len(title) <= 28 else 32
    _textbox(
        slide,
        Inches(1.1),
        Inches(1.75),
        Inches(11.2),
        Inches(2.3),
        title,
        font=TITLE_FONT,
        size=size,
        color=INK,
        bold=True,
        line_spacing=1.1,
    )
    subtitle = str(draft.get("subtitle") or "")
    if subtitle:
        _textbox(
            slide,
            Inches(1.12),
            Inches(4.25),
            Inches(10.5),
            Inches(0.9),
            subtitle,
            font=BODY_FONT,
            size=19,
            color=MUTED,
        )
    _rect(slide, Inches(1.12), Inches(5.55), Inches(1.4), Inches(0.04), accent)
    _textbox(
        slide,
        Inches(1.12),
        Inches(5.85),
        Inches(10.0),
        Inches(0.4),
        f"{date.today().isoformat()}  ·  由 Zode-Agent 平台生成  ·  可继续编辑",
        font=BODY_FONT,
        size=10,
        color=MUTED,
    )
    return slide


def _content_slide(
    prs,
    section: dict[str, Any],
    index: int,
    accent: str,
    scene_label: str,
    bullets: list[str],
    table_data: dict[str, Any] | None,
    image: dict[str, Any] | None = None,
):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _background(slide, PAPER)
    _rect(slide, Inches(0.8), Inches(0.62), Inches(0.34), Inches(0.1), accent)
    _textbox(
        slide,
        Inches(0.8),
        Inches(0.4),
        Inches(8.0),
        Inches(0.3),
        f"SECTION {index:02d} / {scene_label}",
        font=BODY_FONT,
        size=9,
        color=MUTED,
        bold=True,
    )
    _textbox(
        slide,
        Inches(0.8),
        Inches(0.8),
        Inches(11.7),
        Inches(0.95),
        section["heading"],
        font=TITLE_FONT,
        size=28,
        color=INK,
        bold=True,
    )
    _rect(slide, Inches(0.8), Inches(1.78), Inches(1.2), Inches(0.04), accent)
    if image and table_data:
        _add_bullets(slide, Inches(0.82), Inches(2.02), Inches(5.5), Inches(4.6), bullets, accent, 15)
        _add_table(
            slide,
            table_data,
            Inches(6.55),
            Inches(2.05),
            Inches(5.9),
            Inches(2.55),
            accent,
        )
        _add_image(slide, image["path"], Inches(6.55), Inches(4.9), Inches(5.9), Inches(1.8))
        _add_image_caption(slide, image, Inches(6.55), Inches(6.75), Inches(5.9))
    elif image:
        _add_bullets(slide, Inches(0.82), Inches(2.05), Inches(6.0), Inches(4.7), bullets, accent, 17)
        _add_image(slide, image["path"], Inches(6.9), Inches(2.05), Inches(5.55), Inches(3.95))
        _add_image_caption(slide, image, Inches(6.9), Inches(6.1), Inches(5.55))
    elif table_data:
        _add_bullets(slide, Inches(0.82), Inches(2.02), Inches(6.0), Inches(4.6), bullets, accent, 16)
        _add_table(
            slide,
            table_data,
            Inches(7.15),
            Inches(2.05),
            Inches(5.3),
            Inches(4.1),
            accent,
        )
    else:
        _add_bullets(slide, Inches(0.82), Inches(2.05), Inches(11.6), Inches(4.7), bullets, accent, 19)
    slide.notes_slide.notes_text_frame.text = (
        f"讲述提示：{section['heading']}。"
        + ("；".join(bullets[:2]) if bullets else "结合表格说明关键结论。")
    )
    return slide


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    sections = normalize_sections(draft)
    title = str(draft.get("title") or "未命名演示")
    accent = brand_color(draft)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    scene_label = "办公场景"

    slides = [_cover(prs, draft, accent, scene_label)]
    for index, section in enumerate(sections, start=1):
        bullets = section["bullets"] or [
            paragraph[:150] for paragraph in section["paragraphs"][:6]
        ]
        table_data = section.get("table")
        image = resolve_image(section.get("image"), ctx, stem=f"section-{index}")
        if table_data and bullets:
            slides.append(
                _content_slide(
                    prs, section, index, accent, scene_label, bullets[:4], table_data, image
                )
            )
            remaining = bullets[4:]
            if remaining:
                slides.append(
                    _content_slide(prs, section, index, accent, scene_label, remaining[:6], None)
                )
        else:
            chunks = [bullets[i : i + 6] for i in range(0, max(1, len(bullets)), 6)] or [[]]
            for chunk_index, chunk in enumerate(chunks):
                heading = section["heading"] if chunk_index == 0 else f"{section['heading']}（续）"
                slides.append(
                    _content_slide(
                        prs,
                        {**section, "heading": heading},
                        index,
                        accent,
                        scene_label,
                        chunk,
                        table_data if chunk_index == 0 else None,
                        image if chunk_index == 0 else None,
                    )
                )

    closing = prs.slides.add_slide(prs.slide_layouts[6])
    _background(closing, PAPER)
    _rect(closing, Inches(0.78), Inches(1.35), Inches(0.07), Inches(3.6), accent)
    _textbox(
        closing,
        Inches(1.12),
        Inches(1.35),
        Inches(10.0),
        Inches(1.4),
        "谢谢",
        font=TITLE_FONT,
        size=52,
        color=INK,
        bold=True,
    )
    _textbox(
        closing,
        Inches(1.15),
        Inches(2.85),
        Inches(10.2),
        Inches(1.0),
        "下一步：把方案变成行动。",
        font=BODY_FONT,
        size=22,
        color=MUTED,
    )
    slides.append(closing)

    total = len(slides)
    for index, slide in enumerate(slides, start=1):
        _add_footer(slide, total, index, accent, scene_label)

    path = unique_path(ctx.outputs, safe_stem(title), ".pptx")
    prs.core_properties.title = title
    prs.core_properties.author = "Zode-Agent"
    prs.save(str(path))
    return [
        artifact(
            path,
            kind="presentation",
            mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            preview=preview_text(draft),
        )
    ]
