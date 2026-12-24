from __future__ import annotations

import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from app.core.security import ensure_within, safe_filename
from app.skills.base import SkillContext
from app.skills.builtin._common import artifact, safe_stem, unique_path

MAX_FILES = 200
MAX_TOTAL_BYTES = 4 * 1024 * 1024
MAX_FILE_BYTES = 512 * 1024


def _clean_relative_path(raw: str) -> str | None:
    if not raw:
        return None
    path = str(raw).replace("\\", "/").strip()
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path) or path.startswith("~"):
        return None
    parts = [part for part in PurePosixPath(path).parts if part not in {"", "."}]
    if not parts or any(part == ".." for part in parts):
        return None
    return "/".join(parts)


def _readme(draft: dict[str, Any], title: str) -> str:
    lines = [f"# {title}", ""]
    if draft.get("summary"):
        lines += [str(draft["summary"]), ""]
    stack = draft.get("stack") or []
    if stack:
        lines += ["## 技术栈", ""] + [f"- {item}" for item in stack] + [""]
    plan = draft.get("plan") or []
    if plan:
        lines += ["## 实现步骤", ""] + [f"{i}. {item}" for i, item in enumerate(plan, 1)] + [""]
    run_command = draft.get("run_command")
    if run_command:
        lines += ["## 运行", "", "```bash", str(run_command), "```", ""]
    tests = draft.get("tests") or []
    if tests:
        lines += ["## 测试关注点", ""] + [f"- {item}" for item in tests] + [""]
    lines += [
        "## 说明",
        "",
        "本目录由 Zode-Agent 平台生成。代码未在平台内执行，请先在本地环境复核依赖与安全设置。",
        "",
    ]
    return "\n".join(lines)


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "code_project")
    stem = safe_stem(title, "code_project")
    base = ctx.workspace / "work" / "code"
    base.mkdir(parents=True, exist_ok=True)
    project_dir = base / stem
    index = 2
    while project_dir.exists():
        project_dir = base / f"{stem}-{index}"
        index += 1
    project_dir.mkdir(parents=True, exist_ok=True)

    files = [item for item in (draft.get("files") or []) if isinstance(item, dict)]
    written: list[str] = []
    skipped: list[str] = []
    total_bytes = 0
    seen: set[str] = set()
    for item in files[:MAX_FILES]:
        relative = _clean_relative_path(str(item.get("path") or ""))
        if not relative:
            skipped.append(str(item.get("path") or "<invalid>"))
            continue
        if relative in seen:
            skipped.append(relative)
            continue
        content = str(item.get("content") or "")
        size = len(content.encode("utf-8"))
        if size > MAX_FILE_BYTES or total_bytes + size > MAX_TOTAL_BYTES:
            skipped.append(relative)
            continue
        target = ensure_within(project_dir / relative, project_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        seen.add(relative)
        written.append(relative)
        total_bytes += size

    if "README.md" not in seen:
        readme_path = project_dir / "README.md"
        readme_path.write_text(_readme(draft, title), encoding="utf-8")
        written.append("README.md")

    zip_path = unique_path(ctx.outputs, f"{stem}_code", ".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative in written:
            archive.write(project_dir / relative, arcname=f"{stem}/{relative}")

    preview_lines = [title]
    if draft.get("summary"):
        preview_lines.append(str(draft["summary"])[:300])
    preview_lines.append("文件：" + "、".join(written[:20]))
    if skipped:
        preview_lines.append("跳过：" + "、".join(skipped[:10]))
    preview = "\n".join(preview_lines)[:1800]
    return [
        artifact(
            zip_path,
            kind="code",
            mime="application/zip",
            preview=preview,
        )
    ]
