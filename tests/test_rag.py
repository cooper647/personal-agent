from __future__ import annotations

from pathlib import Path

from docx import Document

from app.rag.embeddings import cosine, keyword_score, local_embed
from app.rag.ingest import chunk_text, parse_file


def test_chunking_respects_size_and_overlap():
    text = "\n\n".join([f"第 {index} 段。" + "内容" * 200 for index in range(5)])
    chunks = chunk_text(text, size=300, overlap=50)
    assert len(chunks) >= 2
    assert all(len(chunk) <= 320 for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)


def test_local_embeddings_and_keyword_score():
    query = "新能源汽车出海经销商库存周转"
    related = "海外经销商最关心库存周转和售后确定性"
    unrelated = "今天午餐吃的是番茄鸡蛋面"
    assert cosine(local_embed(query), local_embed(related)) > cosine(
        local_embed(query), local_embed(unrelated)
    )
    assert keyword_score(query, related) > keyword_score(query, unrelated)


def test_parse_markdown_and_docx(tmp_path: Path):
    markdown = tmp_path / "sample.md"
    markdown.write_text("# 标题\n\n这是一段测试内容。", encoding="utf-8")
    assert "测试内容" in parse_file(markdown)

    docx_path = tmp_path / "sample.docx"
    document = Document()
    document.add_heading("测试文档", level=1)
    document.add_paragraph("这是 Word 段落。")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "列一"
    table.cell(0, 1).text = "列二"
    document.save(str(docx_path))
    text = parse_file(docx_path)
    assert "这是 Word 段落" in text
    assert "列一" in text
