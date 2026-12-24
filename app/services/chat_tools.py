"""Tools exposed to the personal chat agent: web, workspace, Office."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.security import ensure_within
from app.core.web import fetch_url, format_results, normalize_search_query, search_web
from app.core.workspace import list_files, read_text, write_text
from app.models import ChatArtifact
from app.skills.base import SkillContext
from app.services.runtime import get_registry

SKILL_BY_KIND = {
    "docx": "docx_generator",
    "pptx": "pptx_generator",
    "xlsx": "xlsx_generator",
    "html": "guizang_ppt",
}


class ToolError(RuntimeError):
    pass


def _artifacts_for(
    session_id: str,
    specs: list[dict[str, Any]],
    settings: Settings,
    db: Session,
) -> list[dict[str, Any]]:
    outputs = ensure_within(
        settings.data_dir / "chat" / session_id / "outputs",
        settings.data_dir,
    )
    outputs.mkdir(parents=True, exist_ok=True)
    result: list[dict[str, Any]] = []
    for spec in specs:
        raw_path = Path(str(spec.get("path") or ""))
        path = ensure_within(raw_path if raw_path.is_absolute() else outputs / raw_path, outputs)
        if not path.exists():
            raise ToolError(f"技能没有生成文件：{path.name}")
        relative = path.relative_to(settings.data_dir).as_posix()
        record = ChatArtifact(
            session_id=session_id,
            name=str(spec.get("name") or path.name),
            kind=str(spec.get("kind") or "file"),
            mime=str(spec.get("mime") or "application/octet-stream"),
            size=path.stat().st_size,
            path=relative,
            preview=str(spec.get("preview") or "")[:4000],
        )
        db.add(record)
        db.flush()
        result.append(
            {
                "id": record.id,
                "name": record.name,
                "kind": record.kind,
                "size": record.size,
                "download_url": f"/api/chat/artifacts/{record.id}/download",
            }
        )
    db.commit()
    return result


def generate_office(
    arguments: dict[str, Any],
    *,
    session_id: str,
    profile: dict[str, str],
    settings: Settings,
    db: Session,
) -> dict[str, Any]:
    kind = str(arguments.get("kind") or "docx").lower().lstrip(".")
    if kind not in SKILL_BY_KIND:
        raise ToolError("kind 必须是 docx、pptx、xlsx 或 html")
    title = str(arguments.get("title") or "未命名交付物").strip()[:120] or "未命名交付物"
    sections = arguments.get("sections")
    if not isinstance(sections, list) or not sections:
        raise ToolError("sections 不能为空；请提供 heading 以及 paragraphs / bullets / table")
    draft: dict[str, Any] = {
        "title": title,
        "subtitle": str(arguments.get("subtitle") or ""),
        "summary": str(arguments.get("summary") or ""),
        "sections": sections,
        "format": kind,
    }
    images = arguments.get("images")
    if isinstance(images, list) and images:
        for section, image in zip(sections, images):
            if isinstance(section, dict) and image:
                section.setdefault(
                    "image",
                    image if isinstance(image, dict) else {"query": str(image)},
                )
    if arguments.get("brand_color"):
        draft["brand_color"] = arguments["brand_color"]
    workspace = settings.data_dir / "chat" / session_id
    outputs = workspace / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    context = SkillContext(
        task_id=f"chat-{session_id}",
        workspace=workspace,
        outputs=outputs,
        settings=settings,
        preferences=profile,
        sources=[],
        prompt=str(arguments.get("style") or arguments.get("prompt") or title),
    )
    try:
        specs = get_registry().execute(SKILL_BY_KIND[kind], draft, context)
    except Exception as exc:  # noqa: BLE001 - tool errors are returned to the model
        raise ToolError(f"Office 生成失败：{str(exc)[:300]}") from exc
    if not specs:
        raise ToolError("Office 技能没有产出文件")
    artifacts = _artifacts_for(session_id, specs, settings, db)
    return {
        "kind": kind,
        "title": title,
        "artifacts": artifacts,
        "message": "文件已生成。请在最终回答中给出下载链接，并说明文件内容。",
    }


def execute_tool(
    name: str,
    arguments: dict[str, Any] | None,
    *,
    session_id: str,
    profile: dict[str, str],
    settings: Settings,
    db: Session,
) -> dict[str, Any]:
    arguments = arguments or {}
    if name == "web_search":
        query = str(arguments.get("query") or "").strip()
        if not query:
            raise ToolError("web_search 需要 query")
        if not settings.web_search_enabled:
            raise ToolError("联网搜索已关闭")
        max_results = int(arguments.get("max_results") or settings.web_search_max_results)
        results = search_web(
            query,
            max_results=max_results,
            endpoint=settings.web_search_endpoint,
            timeout=settings.web_search_timeout,
        )
        return {
            "query": query,
            "normalized_query": normalize_search_query(query),
            "results": results,
            "formatted": format_results(results),
        }
    if name == "web_fetch":
        url = str(arguments.get("url") or "").strip()
        if not url:
            raise ToolError("web_fetch 需要 url")
        if not settings.web_search_enabled:
            raise ToolError("联网搜索已关闭")
        return fetch_url(
            url,
            max_chars=int(arguments.get("max_chars") or 6000),
            timeout=settings.web_search_timeout,
        )
    if name == "office_generate":
        return generate_office(
            arguments,
            session_id=session_id,
            profile=profile,
            settings=settings,
            db=db,
        )
    if name == "workspace_list":
        relative = str(arguments.get("path") or ".")
        return {
            "root": profile.get("workspace_root", ""),
            "path": relative,
            "entries": list_files(
                profile.get("workspace_root"),
                relative,
                limit=int(arguments.get("limit") or 200),
            ),
        }
    if name == "workspace_read":
        relative = str(arguments.get("path") or "").strip()
        if not relative:
            raise ToolError("workspace_read 需要 path")
        return read_text(profile.get("workspace_root"), relative)
    if name == "workspace_write":
        relative = str(arguments.get("path") or "").strip()
        content = arguments.get("content")
        if not relative or content is None:
            raise ToolError("workspace_write 需要 path 和 content")
        return write_text(profile.get("workspace_root"), relative, str(content))
    raise ToolError(f"未知工具：{name}")
