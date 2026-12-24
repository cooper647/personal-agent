from __future__ import annotations

from pathlib import Path

from app.config import get_settings
from app.skills.base import SkillContext
from app.services.runtime import get_registry


def test_guizang_ppt_skill_is_registered_and_vendored():
    registry = get_registry()
    manifest = registry.get("guizang_ppt")
    assert manifest is not None
    assert manifest.enabled is True
    assert "office" in manifest.scenes
    root = get_settings().project_root
    assert (root / "third_party" / "guizang-ppt-skill" / "SKILL.md").exists()
    assert (root / "third_party" / "guizang-ppt-skill" / "assets" / "template.html").exists()
    assert (root / "LICENSE").exists()


def test_guizang_html_task_generates_single_file_deck(client):
    response = client.post(
        "/api/tasks",
        json={
            "prompt": "用归藏风格做一份网页 PPT，主题是 AI 个人助手。",
            "scene": "office",
            "params": {"review": False, "fast": True, "format": "html"},
        },
    )
    assert response.status_code == 201, response.text
    task = response.json()
    assert task["status"] == "succeeded", task
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert "guizang_ppt" in detail["skills_used"]
    artifact = next(item for item in detail["artifacts"] if item["kind"] == "html_deck")
    assert artifact["name"].endswith(".html")
    download = client.get(artifact["download_url"])
    assert download.status_code == 200
    text = download.content.decode("utf-8")
    assert text.startswith("<!DOCTYPE html>")
    assert 'data-family="magazine"' in text
    assert "<div id=\"deck\">" in text
    assert "[必填]" not in text


def test_guizang_swiss_style_from_prompt(tmp_path: Path):
    draft = {
        "title": "瑞士风格演示",
        "subtitle": "Swiss Style",
        "summary": "一个测试。",
        "sections": [
            {
                "heading": "第一节",
                "paragraphs": ["段落。"],
                "bullets": ["要点一", "要点二"],
            }
        ],
    }
    context = SkillContext(
        task_id="test",
        workspace=tmp_path,
        outputs=tmp_path,
        settings=get_settings(),
        prompt="用瑞士风格做一份网页 PPT",
    )
    artifacts = get_registry().execute("guizang_ppt", draft, context)
    text = Path(artifacts[0]["path"]).read_text(encoding="utf-8")
    assert 'data-family="swiss"' in text
    assert 'data-layout="S03"' in text
    assert "[必填]" not in text
