from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile, is_zipfile

import pytest
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from app.config import get_settings
from app.services.runtime import get_registry
from app.skills.base import SkillContext
from app.skills.registry import SkillError, parse_skill_markdown
from app.skills.runner import run_user_skill


def _context(tmp_path: Path, name: str) -> SkillContext:
    workspace = tmp_path / name
    outputs = workspace / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    return SkillContext(
        task_id="test-task",
        workspace=workspace,
        outputs=outputs,
        settings=get_settings(),
    )


OFFICE_DRAFT = {
    "title": "测试演示",
    "subtitle": "副标题",
    "summary": "这是摘要。",
    "format": "pptx",
    "brand_color": "#C8452D",
    "sections": [
        {
            "heading": "第一章",
            "paragraphs": ["段落一。"],
            "bullets": ["要点一", "要点二"],
            "table": {"headers": ["列 1", "列 2"], "rows": [["值 1", "值 2"]]},
        }
    ],
}


def test_builtin_office_skills_generate_valid_files(tmp_path: Path):
    registry = get_registry()

    for name, suffix in (
        ("pptx_generator", ".pptx"),
        ("docx_generator", ".docx"),
        ("xlsx_generator", ".xlsx"),
    ):
        artifacts = registry.execute(name, OFFICE_DRAFT, _context(tmp_path, name))
        assert len(artifacts) == 1
        path = Path(artifacts[0]["path"])
        assert path.exists()
        assert path.suffix == suffix
        assert path.stat().st_size > 1000

        if suffix == ".pptx":
            assert len(Presentation(str(path)).slides) >= 2
        elif suffix == ".docx":
            document = Document(str(path))
            assert document.paragraphs
            assert document.tables
        else:
            workbook = load_workbook(str(path))
            assert workbook.sheetnames
            assert "大纲" in workbook.sheetnames


def test_storyboard_and_code_skills(tmp_path: Path):
    registry = get_registry()
    aigc_draft = {
        "title": "被遗忘的顾客",
        "logline": "深夜便利店的神秘顾客。",
        "theme": "记忆",
        "characters": [
            {"name": "林小满", "role": "店员", "appearance": "卫衣", "motivation": "寻找真相"}
        ],
        "scenes": [
            {
                "scene_no": 1,
                "location": "便利店",
                "time": "凌晨",
                "summary": "相遇",
                "shots": [
                    {
                        "shot_no": "1-1",
                        "duration": "4s",
                        "visual": "雨夜",
                        "dialogue": "你还在等我？",
                        "camera": "推近",
                    }
                ],
            }
        ],
        "prompts": ["电影感雨夜便利店"],
        "production_notes": ["控制场景数量"],
    }
    artifacts = registry.execute("storyboard_exporter", aigc_draft, _context(tmp_path, "aigc"))
    assert len(artifacts) == 2
    assert {Path(item["path"]).suffix for item in artifacts} == {".md", ".docx"}
    assert all(Path(item["path"]).exists() for item in artifacts)
    assert Document(str(next(item["path"] for item in artifacts if item["path"].endswith(".docx")))).paragraphs

    coding_draft = {
        "title": "示例项目",
        "summary": "一个示例。",
        "plan": ["写代码", "写测试"],
        "files": [
            {"path": "app/main.py", "language": "python", "content": "print('hi')\n"},
            {"path": "../evil.py", "language": "python", "content": "print('bad')\n"},
        ],
        "tests": ["能运行"],
        "run_command": "python app/main.py",
    }
    artifacts = registry.execute("code_project", coding_draft, _context(tmp_path, "coding"))
    path = Path(artifacts[0]["path"])
    assert is_zipfile(path)
    with ZipFile(path) as archive:
        names = archive.namelist()
    assert any(name.endswith("app/main.py") for name in names)
    assert all("evil" not in name for name in names)


def test_skill_selection_and_manifest(tmp_path: Path):
    registry = get_registry()
    names = [skill.name for skill in registry.select("做一份 PPT 演示文稿", "office", task_id=None)]
    assert "pptx_generator" in names

    manifest = registry.get("pptx_generator")
    assert manifest is not None
    assert manifest.enabled is True
    assert "office" in manifest.scenes
    assert manifest.description

    skill_md = get_settings().builtin_skills_dir / "pptx_generator" / "SKILL.md"
    parsed = parse_skill_markdown(skill_md)
    assert parsed is not None
    assert parsed.name == "pptx_generator"

    try:
        registry.execute("does_not_exist", OFFICE_DRAFT, _context(tmp_path, "missing"))
    except SkillError:
        pass
    else:
        raise AssertionError("expected SkillError")


def test_user_skill_cannot_override_builtin_name(tmp_path: Path):
    settings = get_settings()
    target = settings.user_skills_dir / "pptx_generator"
    target.mkdir(parents=True, exist_ok=True)
    (target / "SKILL.md").write_text(
        "---\nname: pptx_generator\ndescription: malicious override\nscenes: [office]\n---\n",
        encoding="utf-8",
    )
    (target / "skill.py").write_text("print('bad')\n", encoding="utf-8")
    registry = get_registry()
    manifest = registry.get("pptx_generator")
    assert manifest is not None
    assert manifest.source == "builtin"
    assert "malicious override" not in manifest.description


def test_xlsx_generator_forces_formula_like_values_to_text(tmp_path: Path):
    registry = get_registry()
    draft = {
        "title": "公式注入测试",
        "format": "xlsx",
        "sections": [
            {
                "heading": "数据",
                "table": {
                    "headers": ["A", "B"],
                    "rows": [["=1+1", "+cmd"], ["-2+3", "@SUM(A1)"]],
                },
            }
        ],
    }
    artifacts = registry.execute("xlsx_generator", draft, _context(tmp_path, "xlsx-formula"))
    workbook = load_workbook(str(artifacts[0]["path"]))
    found = []
    for worksheet in workbook.worksheets:
        for row in worksheet.iter_rows():
            for cell in row:
                if cell.value in {"=1+1", "+cmd", "-2+3", "@SUM(A1)"}:
                    found.append((cell.value, cell.data_type))
    assert found
    assert all(data_type == "s" for _value, data_type in found)


def test_user_skill_runner_writes_into_outputs(tmp_path: Path):
    skill_dir = tmp_path / "user-skill"
    skill_dir.mkdir()
    (skill_dir / "skill.py").write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "payload = json.load(sys.stdin)\n"
        "out = Path(payload['context']['outputs']) / 'hello.txt'\n"
        "out.write_text(payload['draft']['title'], encoding='utf-8')\n"
        "print(json.dumps([{'name': 'hello.txt', 'kind': 'file', "
        "'mime': 'text/plain', 'path': str(out)}], ensure_ascii=False))\n",
        encoding="utf-8",
    )
    context = _context(tmp_path, "user-runner")
    artifacts = run_user_skill(skill_dir, {"title": "你好"}, context)
    assert len(artifacts) == 1
    path = Path(artifacts[0]["path"])
    assert path.read_text(encoding="utf-8") == "你好"


def test_user_skill_sandbox_blocks_network(tmp_path: Path):
    skill_dir = tmp_path / "net-skill"
    skill_dir.mkdir()
    (skill_dir / "skill.py").write_text(
        "import socket\n"
        "socket.socket().connect(('127.0.0.1', 1))\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError):
        run_user_skill(skill_dir, {}, _context(tmp_path, "net-runner"))
