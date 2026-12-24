"""Safe, text-only file access inside a user-configured workspace root."""
from __future__ import annotations

from pathlib import Path

from app.config import PROJECT_ROOT

DENY_PARTS = {".git", ".ssh"}
DENY_NAMES = {".env"}
MAX_BYTES = 1_000_000
SKIP_DIRS = {".git", ".ssh", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache"}


class WorkspaceError(RuntimeError):
    pass


def resolve_root(root: str | Path | None) -> Path:
    value = str(root or "").strip() or str(PROJECT_ROOT / "workspace")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path = path.resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _denied(relative: Path) -> bool:
    parts = set(relative.parts)
    if parts & DENY_PARTS:
        return True
    if relative.name in DENY_NAMES or relative.name.startswith(".env."):
        return True
    return False


def _safe(root: Path, relative: str | Path) -> Path:
    raw = Path(str(relative or "."))
    target = (root / raw).resolve() if not raw.is_absolute() else raw.resolve()
    if target != root and root not in target.parents:
        raise WorkspaceError("路径超出工作区根目录")
    try:
        rel = target.relative_to(root)
    except ValueError as exc:
        raise WorkspaceError("路径超出工作区根目录") from exc
    if _denied(rel):
        raise WorkspaceError("该路径被工作区安全策略禁止")
    return target


def resolve_path(root: str | Path | None, relative: str | Path) -> Path:
    """Resolve a file inside the workspace with the same safety checks as text access."""
    base = resolve_root(root)
    return _safe(base, relative)


def list_files(root: str | Path | None, relative: str = ".", limit: int = 200) -> list[dict[str, object]]:
    base = resolve_root(root)
    target = _safe(base, relative)
    if not target.exists():
        raise WorkspaceError(f"目录不存在：{relative}")
    if target.is_file():
        return [{"path": target.relative_to(base).as_posix(), "type": "file", "size": target.stat().st_size}]
    results: list[dict[str, object]] = []
    for path in sorted(target.rglob("*")):
        if len(results) >= max(1, limit):
            break
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            rel = path.relative_to(base)
        except ValueError:
            continue
        if _denied(rel):
            continue
        results.append(
            {
                "path": rel.as_posix(),
                "type": "dir" if path.is_dir() else "file",
                "size": 0 if path.is_dir() else path.stat().st_size,
            }
        )
    return results


def read_text(root: str | Path | None, relative: str, max_bytes: int = MAX_BYTES) -> dict[str, object]:
    base = resolve_root(root)
    target = _safe(base, relative)
    if not target.exists() or not target.is_file():
        raise WorkspaceError(f"文件不存在：{relative}")
    size = target.stat().st_size
    if size > max_bytes:
        raise WorkspaceError(f"文件过大（{size} bytes），上限 {max_bytes} bytes")
    try:
        content = target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise WorkspaceError("只能读取 UTF-8 文本文件") from exc
    return {
        "path": target.relative_to(base).as_posix(),
        "size": size,
        "content": content,
    }


def write_text(root: str | Path | None, relative: str, content: str, max_bytes: int = MAX_BYTES) -> dict[str, object]:
    base = resolve_root(root)
    target = _safe(base, relative)
    data = content.encode("utf-8")
    if len(data) > max_bytes:
        raise WorkspaceError(f"写入内容过大（{len(data)} bytes），上限 {max_bytes} bytes")
    if target.exists() and target.is_dir():
        raise WorkspaceError("目标路径是目录，不能写入")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {
        "path": target.relative_to(base).as_posix(),
        "size": len(data),
        "written": True,
    }
