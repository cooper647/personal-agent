from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from app.core.images import image_data_uri, resolve_image
from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, normalize_sections, safe_stem, unique_path


def _esc(value: Any) -> str:
    return html.escape(str(value or ""))


def _list_html(items: list[str]) -> str:
    if not items:
        return ""
    return (
        '<ul style="margin:2vh 0 0;padding-left:1.4em;display:grid;gap:1.1vh;'
        'font-family:var(--sans),var(--sans-zh);font-size:max(14px,1.05vw);'
        'line-height:1.65">'
        + "".join(f"<li>{_esc(item)}</li>" for item in items)
        + "</ul>"
    )


def _table_html(table: dict[str, Any]) -> str:
    headers = [str(item) for item in (table.get("headers") or [])]
    rows = table.get("rows") or []
    if not headers or not rows:
        return ""
    head = "".join(f"<th>{_esc(item)}</th>" for item in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{_esc(value)}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return (
        '<table style="width:100%;border-collapse:collapse;margin-top:2vh;'
        'font-family:var(--sans),var(--sans-zh);font-size:max(12px,.92vw);'
        'line-height:1.5;border-top:1px solid var(--border-subtle)">'
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    )


def _section_body(section: dict[str, Any]) -> str:
    paragraphs = "".join(
        f'<p class="lead" data-anim style="max-width:74vw;margin-top:1.2vh">{_esc(paragraph)}</p>'
        for paragraph in section["paragraphs"]
    )
    bullets = _list_html(section["bullets"])
    table = _table_html(section.get("table") or {})
    return paragraphs + bullets + table


def _image_html(section: dict[str, Any], swiss: bool) -> str:
    image = section.get("resolved_image") or {}
    path = str(image.get("path") or "")
    if not path:
        return ""
    caption = _esc(image.get("caption") or "")
    src = image_data_uri(path)
    alt = caption or "illustration"
    if swiss:
        return (
            '<figure style="margin:0;display:flex;flex-direction:column;gap:1vh">'
            f'<img src="{src}" alt="{alt}" style="width:100%;height:auto;display:block;object-fit:cover"/>'
            f'<figcaption style="font-family:var(--sans),var(--sans-zh);font-size:max(11px,.8vw);color:var(--text-helper)">{caption}</figcaption>'
            "</figure>"
        )
    return (
        '<figure class="frame-img r-16x10" style="margin:0">'
        f'<img src="{src}" alt="{alt}" style="width:100%;height:auto;display:block"/>'
        f'<figcaption class="img-cap">{caption}</figcaption>'
        "</figure>"
    )


def _section_with_image(section: dict[str, Any], swiss: bool) -> str:
    body = _section_body(section)
    image = _image_html(section, swiss)
    if not image:
        return body
    return (
        '<div style="display:grid;grid-template-columns:1.15fr .85fr;gap:3.5vw;align-items:start">'
        f"<div>{body}</div>{image}</div>"
    )


def _magazine_slides(title: str, subtitle: str, summary: str, sections: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    total = len(sections) + 2
    notes: list[dict[str, Any]] = []
    cover = f"""
<section class="slide hero dark" data-slide-id="cover">
  <div class="chrome"><div>个人分享 · {_esc(subtitle or 'Zode-Agent')}</div><div>Vol.01</div></div>
  <div class="frame" style="display:grid;gap:4vh;align-content:center;min-height:80vh">
    <div class="kicker" data-anim>PERSONAL AGENT</div>
    <h1 class="h-hero" data-anim>{_esc(title)}</h1>
    <h2 class="h-sub" data-anim>{_esc(subtitle)}</h2>
    <p class="lead" style="max-width:62vw" data-anim>{_esc(summary)}</p>
    <div class="meta-row" data-anim><span>Zode-Agent</span><span>·</span><span>Guizang PPT Skill</span></div>
  </div>
  <div class="foot"><div>Generated with Guizang PPT Skill</div><div>— {date.today().year} —</div></div>
</section>"""
    notes.append(
        {
            "id": "cover",
            "title": title,
            "section": "开场",
            "minutes": 0.6,
            "purpose": "建立主题和现场预期",
            "talk": [summary or title],
            "transition": "进入第一个章节",
        }
    )
    body: list[str] = []
    for index, section in enumerate(sections, start=1):
        theme = "light" if index % 2 else "dark"
        heading = section["heading"]
        page = index + 1
        body.append(
            f"""
<section class="slide {theme}" data-slide-id="section-{index}">
  <div class="chrome"><div>{_esc(title)}</div><div>{page:02d} / {total:02d}</div></div>
  <div class="frame" style="padding-top:3vh">
    <div class="kicker" data-anim>Section {index:02d}</div>
    <h2 class="h-xl" data-anim>{_esc(heading)}</h2>
    {_section_with_image(section, False)}
  </div>
  <div class="foot"><div>{_esc(heading)}</div><div>{page:02d} / {total:02d}</div></div>
</section>"""
        )
        notes.append(
            {
                "id": f"section-{index}",
                "title": heading,
                "section": f"第 {index} 节",
                "minutes": 1.0,
                "purpose": f"讲清 {heading}",
                "talk": section["bullets"][:3] or section["paragraphs"][:2],
                "transition": "进入下一页",
            }
        )
    closing = f"""
<section class="slide hero light" data-slide-id="closing">
  <div class="chrome"><div>收束 · Closing</div><div>{total:02d} / {total:02d}</div></div>
  <div class="frame" style="display:grid;gap:3vh;align-content:center;min-height:80vh">
    <div class="kicker" data-anim>THANK YOU</div>
    <h1 class="h-hero" data-anim>谢谢</h1>
    <p class="lead" style="max-width:58vw" data-anim>{_esc(summary)}</p>
    <div class="meta-row" data-anim><span>Zode-Agent</span><span>·</span><span>Guizang PPT Skill</span></div>
  </div>
  <div class="foot"><div>{_esc(title)}</div><div>— END —</div></div>
</section>"""
    notes.append(
        {
            "id": "closing",
            "title": "谢谢",
            "section": "收束",
            "minutes": 0.5,
            "purpose": "回扣主题并结束",
            "talk": [summary or title],
            "transition": "结束",
        }
    )
    return cover + "".join(body) + closing, notes


def _swiss_slides(title: str, subtitle: str, summary: str, sections: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    total = len(sections) + 2
    notes: list[dict[str, Any]] = []
    cover = f"""
<section class="slide accent" data-slide-id="cover" data-layout="S01" data-animate="hero">
  <div class="canvas-card">
    <canvas class="ascii-bg" aria-hidden="true"></canvas>
    <div class="chrome-min"><div class="l">{_esc(title)}</div><div class="r">GZ · {date.today().year} · 01 / {total:02d}</div></div>
    <div style="flex:1;padding:0;display:grid;grid-template-rows:auto 1fr auto;gap:2.6vh">
      <div data-anim="kicker" class="t-meta" style="color:rgba(var(--accent-on-rgb),.78);letter-spacing:.22em">PERSONAL AGENT · SWISS</div>
      <h1 data-anim="title" style="align-self:center;font-family:var(--sans),var(--sans-zh);font-weight:200;font-size:min(11.6vw,19vh);line-height:.94;letter-spacing:-.025em;color:var(--accent-on)">{_esc(title)}</h1>
      <div data-anim="bottom" style="display:grid;grid-template-rows:auto auto;gap:1.6vh;border-top:1px solid rgba(var(--accent-on-rgb),.22);padding-top:2vh">
        <div data-anim="lead" class="lead" style="max-width:52ch;color:rgba(var(--accent-on-rgb),.86)">{_esc(summary)}</div>
        <div style="display:flex;justify-content:space-between;align-items:end">
          <div class="t-meta" style="color:rgba(var(--accent-on-rgb),.6)">{_esc(subtitle)}</div>
          <div class="t-meta" style="color:rgba(var(--accent-on-rgb),.6)">→ swipe / arrow keys</div>
        </div>
      </div>
    </div>
  </div>
</section>"""
    notes.append(
        {
            "id": "cover",
            "title": title,
            "section": "开场",
            "minutes": 0.6,
            "purpose": "建立主题和现场预期",
            "talk": [summary or title],
            "transition": "进入第一个章节",
        }
    )
    body: list[str] = []
    for index, section in enumerate(sections, start=1):
        heading = section["heading"]
        page = index + 1
        body.append(
            f"""
<section class="slide" data-slide-id="section-{index}" data-layout="S03" data-animate="statement-rise">
  <div class="canvas-card">
    <div class="chrome-min"><div class="l">{_esc(title)}</div><div class="r">{page:02d} / {total:02d}</div></div>
    <div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:2.2vh">
      <div class="t-meta" style="letter-spacing:.2em">SECTION {index:02d}</div>
      <h2 class="h-xl" data-anim="title">{_esc(heading)}</h2>
      {_section_with_image(section, True)}
    </div>
  </div>
</section>"""
        )
        notes.append(
            {
                "id": f"section-{index}",
                "title": heading,
                "section": f"第 {index} 节",
                "minutes": 1.0,
                "purpose": f"讲清 {heading}",
                "talk": section["bullets"][:3] or section["paragraphs"][:2],
                "transition": "进入下一页",
            }
        )
    closing = f"""
<section class="slide split" data-slide-id="closing" data-layout="S09" data-animate="split-statement">
  <div class="canvas-card">
    <div class="split-half">
      <div class="half b-accent">
        <canvas class="ascii-bg" aria-hidden="true"></canvas>
        <div class="chrome-min"><div class="l">CLOSING</div><div class="r">{total:02d} / {total:02d}</div></div>
        <div style="flex:1;display:grid;align-content:center;gap:2vh">
          <div class="t-meta" style="color:rgba(var(--accent-on-rgb),.78);letter-spacing:.2em">THANK YOU</div>
          <h2 class="h-xl" data-anim="title" style="color:var(--accent-on)">谢谢</h2>
        </div>
      </div>
      <div class="half">
        <div class="chrome-min"><div class="l">TAKEAWAYS</div><div class="r">{_esc(title)}</div></div>
        <div style="flex:1;display:flex;flex-direction:column;justify-content:center;gap:2vh">
          <h3 class="h-sub">{_esc(summary)}</h3>
          {_list_html([item for section in sections for item in section["bullets"]][:3])}
        </div>
      </div>
    </div>
  </div>
</section>"""
    notes.append(
        {
            "id": "closing",
            "title": "谢谢",
            "section": "收束",
            "minutes": 0.5,
            "purpose": "回扣主题并结束",
            "talk": [summary or title],
            "transition": "结束",
        }
    )
    return cover + "".join(body) + closing, notes


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名演示")
    subtitle = str(draft.get("subtitle") or "")
    summary = str(draft.get("summary") or "")
    sections = normalize_sections(draft)
    for index, section in enumerate(sections, start=1):
        section["resolved_image"] = resolve_image(
            section.get("image"), ctx, stem=f"guizang-{index}"
        )
    prompt = (ctx.prompt or "").lower()
    swiss = any(token in prompt for token in ("瑞士", "swiss", "国际主义"))

    template_name = "template-swiss.html" if swiss else "template.html"
    template_path = (
        ctx.settings.project_root
        / "third_party"
        / "guizang-ppt-skill"
        / "assets"
        / template_name
    )
    if not template_path.exists():
        raise FileNotFoundError(f"Guizang template not found: {template_path}")
    text = template_path.read_text(encoding="utf-8")

    if swiss:
        slides, notes = _swiss_slides(title, subtitle, summary, sections)
    else:
        slides, notes = _magazine_slides(title, subtitle, summary, sections)

    deck_start = text.find('<div id="deck">')
    nav_start = text.find('<div id="nav">', deck_start)
    if deck_start == -1 or nav_start == -1:
        raise ValueError("Guizang template has no deck/nav container")
    text = (
        text[: deck_start + len('<div id="deck">')]
        + "\n"
        + slides
        + "\n"
        + text[nav_start:]
    )
    text = re.sub(
        r"<title>.*?</title>",
        f"<title>{_esc(title)}</title>",
        text,
        count=1,
        flags=re.S,
    )
    notes_start = text.find("const SPEAKER_NOTES = [")
    notes_end = text.find("window.__SPEAKER_NOTES__ = SPEAKER_NOTES;", notes_start)
    if notes_start != -1 and notes_end != -1:
        text = (
            text[:notes_start]
            + "const SPEAKER_NOTES = "
            + json.dumps(notes, ensure_ascii=False)
            + ";\n"
            + text[notes_end:]
        )
    text = text.replace("[必填]", _esc(title))

    path = unique_path(ctx.outputs, f"Guizang-{safe_stem(title)}", ".html")
    path.write_text(text, encoding="utf-8")
    preview = f"{title}\n" + "\n".join(f"- {section['heading']}" for section in sections)
    return [
        artifact(
            path,
            kind="html_deck",
            mime="text/html",
            preview=preview[:1800],
        )
    ]
