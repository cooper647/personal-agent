"""File parsing and chunking for the RAG knowledge base."""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup


class IngestError(ValueError):
    pass


def clean_text(text: str) -> str:
    text = (text or "").replace("\x00", " ")
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_file(path: Path, mime: str = "", filename: str = "") -> str:
    suffix = Path(filename or path.name).suffix.lower()
    try:
        if suffix in {".txt", ".md", ".markdown", ".log", ".rst"}:
            return clean_text(path.read_text(encoding="utf-8", errors="ignore"))
        if suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
            return clean_text(json.dumps(data, ensure_ascii=False, indent=2))
        if suffix == ".csv":
            rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8-sig", errors="ignore"))))
            return clean_text("\n".join(" | ".join(row) for row in rows if any(cell.strip() for cell in row)))
        if suffix in {".html", ".htm"}:
            soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            return clean_text(soup.get_text("\n"))
        if suffix == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            pages = [(page.extract_text() or "") for page in reader.pages]
            return clean_text("\n\n".join(pages))
        if suffix == ".docx":
            from docx import Document

            document = Document(str(path))
            parts = [p.text for p in document.paragraphs if p.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
            return clean_text("\n".join(parts))
        if suffix == ".xlsx":
            from openpyxl import load_workbook

            workbook = load_workbook(str(path), read_only=True, data_only=True)
            parts = []
            for sheet in workbook.worksheets:
                parts.append(f"# {sheet.title}")
                for row in sheet.iter_rows(values_only=True):
                    values = [str(cell) for cell in row if cell is not None]
                    if values:
                        parts.append(" | ".join(values))
            workbook.close()
            return clean_text("\n".join(parts))
    except Exception as exc:  # parsing libraries raise many exception types
        raise IngestError(f"无法解析 {filename or path.name}：{exc}") from exc
    raise IngestError(f"不支持的文件类型：{suffix or '未知'}（支持 txt/md/pdf/docx/xlsx/csv/html/json）")


def chunk_text(text: str, size: int = 700, overlap: int = 100) -> list[str]:
    text = clean_text(text)
    if not text:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) > size:
            if current:
                chunks.append(current.strip())
                current = ""
            step = max(1, size - overlap)
            for start in range(0, len(paragraph), step):
                piece = paragraph[start : start + size].strip()
                if piece:
                    chunks.append(piece)
            continue
        if len(current) + len(paragraph) + 1 <= size:
            current = (current + "\n" + paragraph).strip()
        else:
            if current:
                chunks.append(current.strip())
            current = (current[-overlap:] + "\n" + paragraph).strip() if overlap and current else paragraph
    if current.strip():
        chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk.strip()]
