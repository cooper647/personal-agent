from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.config import get_settings
from app.core.images import image_candidates, resolve_image
from app.skills.base import SkillContext
from app.skills.builtin._common import normalize_sections
from app.services.runtime import get_registry


def _make_image(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (640, 360), (20, 120, 220)).save(path)


def _context(tmp_path: Path, prompt: str = "") -> SkillContext:
    return SkillContext(
        task_id="image-test",
        workspace=tmp_path,
        outputs=tmp_path / "outputs",
        settings=get_settings(),
        prompt=prompt,
    )


def test_normalize_sections_preserves_image():
    sections = normalize_sections(
        {
            "title": "T",
            "sections": [
                {
                    "heading": "H",
                    "bullets": ["b"],
                    "image": {"query": "AI assistant", "page": "https://example.com/post", "caption": "示意图"},
                }
            ],
        }
    )
    assert sections[0]["image"]["query"] == "AI assistant"
    assert sections[0]["image"]["page"] == "https://example.com/post"
    assert sections[0]["image"]["caption"] == "示意图"


def test_image_candidates_from_html():
    html = """
    <html><head>
      <meta property="og:image" content="https://example.com/og.jpg">
    </head><body>
      <img src="/a.jpg" alt="A">
      <img data-src="https://example.com/b.jpg" alt="B">
      <img srcset="https://example.com/c.jpg 1x, https://example.com/d.jpg 2x">
      <img src="https://example.com/logo.png" alt="logo">
      <img src="data:image/png;base64,AAAA">
    </body></html>
    """
    candidates = image_candidates(html, "https://example.com/post")
    urls = [item["url"] for item in candidates]
    assert urls == [
        "https://example.com/og.jpg",
        "https://example.com/a.jpg",
        "https://example.com/b.jpg",
        "https://example.com/c.jpg",
        "https://example.com/d.jpg",
    ]
    assert candidates[0]["alt"] == "网页主图"


def test_resolve_image_from_page(tmp_path: Path, monkeypatch):
    _make_image(tmp_path / "cover.jpg")
    monkeypatch.setattr(
        "app.core.images.extract_images_from_page",
        lambda *args, **kwargs: [
            {
                "path": str(tmp_path / "cover.jpg"),
                "caption": "网页图片",
                "source": "https://example.com/a.jpg",
                "page": "https://example.com/post",
                "query": "",
            }
        ],
    )
    context = _context(tmp_path)
    resolved = resolve_image({"page": "https://example.com/post"}, context)
    assert resolved is not None
    assert resolved["path"] == str(tmp_path / "cover.jpg")
    assert resolved["page"] == "https://example.com/post"


def test_pptx_generator_inserts_local_image(tmp_path: Path):
    _make_image(tmp_path / "cover.jpg")
    draft = {
        "title": "带图 PPT",
        "summary": "图片测试",
        "sections": [
            {
                "heading": "第一节",
                "bullets": ["要点一", "要点二"],
                "image": {"path": "cover.jpg", "caption": "测试图片"},
            }
        ],
    }
    artifacts = get_registry().execute("pptx_generator", draft, _context(tmp_path))
    presentation = Presentation(artifacts[0]["path"])
    pictures = [
        shape
        for slide in presentation.slides
        for shape in slide.shapes
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE
    ]
    assert pictures, "expected at least one picture in the generated PPTX"


def test_guizang_html_embeds_image(tmp_path: Path):
    _make_image(tmp_path / "cover.jpg")
    draft = {
        "title": "带图网页 PPT",
        "summary": "图片测试",
        "sections": [
            {
                "heading": "第一节",
                "bullets": ["要点一"],
                "image": {"path": "cover.jpg", "caption": "测试图片"},
            }
        ],
    }
    artifacts = get_registry().execute(
        "guizang_ppt", draft, _context(tmp_path, prompt="做一份网页 PPT")
    )
    text = Path(artifacts[0]["path"]).read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in text
    assert "测试图片" in text
