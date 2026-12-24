"""Shared helpers for built-in skills."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.security import safe_filename, validate_hex_color


def normalize_sections(draft: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in draft.get("sections") or []:
        if not isinstance(item, dict):
            continue
        heading = str(item.get("heading") or "未命名章节").strip() or "未命名章节"
        paragraphs = [
            str(value).strip()
            for value in (item.get("paragraphs") or [])
            if str(value).strip()
        ]
        bullets = [
            str(value).strip()
            for value in (item.get("bullets") or [])
            if str(value).strip()
        ]
        table = item.get("table")
        normalized_table = None
        if isinstance(table, dict):
            headers = [str(h).strip() for h in (table.get("headers") or [])]
            rows = [
                [str(cell).strip() for cell in row]
                for row in (table.get("rows") or [])
                if isinstance(row, list)
            ]
            if headers and rows:
                width = len(headers)
                rows = [(row + [""] * width)[:width] for row in rows]
                normalized_table = {"headers": headers, "rows": rows}
        image = item.get("image")
        normalized_image = None
        if isinstance(image, dict):
            normalized_image = {
                key: str(image.get(key) or "").strip()
                for key in ("query", "url", "path", "page", "caption", "source")
                if str(image.get(key) or "").strip()
            } or None
        elif isinstance(image, str) and image.strip():
            normalized_image = {"query": image.strip()}
        if not paragraphs and not bullets and not normalized_table and not normalized_image:
            continue
        result.append(
            {
                "heading": heading,
                "paragraphs": paragraphs,
                "bullets": bullets,
                "table": normalized_table,
                "image": normalized_image,
            }
        )
    return result


def safe_stem(title: str, default: str = "交付物") -> str:
    stem = safe_filename(title or default, default)
    return stem[:90] or default


def unique_path(outputs: Path, stem: str, suffix: str) -> Path:
    outputs.mkdir(parents=True, exist_ok=True)
    candidate = outputs / f"{stem}{suffix}"
    index = 2
    while candidate.exists():
        candidate = outputs / f"{stem}-{index}{suffix}"
        index += 1
    return candidate


def preview_text(draft: dict[str, Any], max_sections: int = 8) -> str:
    lines: list[str] = []
    title = draft.get("title") or "未命名交付物"
    lines.append(str(title))
    if draft.get("summary"):
        lines.append(str(draft["summary"])[:300])
    for section in normalize_sections(draft)[:max_sections]:
        lines.append(f"\n## {section['heading']}")
        for bullet in section["bullets"][:3]:
            lines.append(f"- {bullet}")
        for paragraph in section["paragraphs"][:1]:
            lines.append(paragraph[:200])
        if section.get("table"):
            lines.append("（含表格）")
        if section.get("image"):
            lines.append("（含图片）")
    text = "\n".join(lines)
    return text[:1800]


def brand_color(draft: dict[str, Any]) -> str:
    return validate_hex_color(draft.get("brand_color"))


def artifact(path: Path, kind: str, mime: str, preview: str) -> dict[str, Any]:
    return {
        "name": path.name,
        "kind": kind,
        "mime": mime,
        "path": str(path),
        "preview": preview,
    }
