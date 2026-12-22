"""Path, filename and archive safety helpers."""
from __future__ import annotations

import hashlib
import mimetypes
import re
import shutil
import zipfile
from pathlib import Path

_INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def hash_api_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def safe_filename(name: str, default: str = "file") -> str:
    base = Path(str(name or "")).name
    base = _INVALID_FILENAME.sub("_", base).strip(" .")
    base = re.sub(r"\s+", " ", base)
    if not base or base in {".", ".."}:
        base = default
    if len(base) > 120:
        stem, suffix = Path(base).stem, Path(base).suffix
        base = stem[: 120 - len(suffix)] + suffix
    return base


def is_within(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def ensure_within(path: Path, base: Path) -> Path:
    resolved = path.resolve()
    if not is_within(resolved, base):
        raise ValueError("path escapes the allowed directory")
    return resolved


def guess_mime(filename: str) -> str:
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


def validate_hex_color(value: str | None, default: str = "#C8452D") -> str:
    if value and _HEX_COLOR.match(value.strip()):
        return value.strip()
    return default


def validate_zip(zip_path: Path, max_files: int = 80, max_total_bytes: int = 20 * 1024 * 1024) -> list[zipfile.ZipInfo]:
    try:
        archive = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError) as exc:
        raise ValueError(f"不是合法的 zip 文件：{exc}") from exc
    with archive:
        infos = archive.infolist()
        if len(infos) > max_files:
            raise ValueError("压缩包内文件数量过多")
        total = 0
        for info in infos:
            name = info.filename.replace("\\", "/")
            if name.startswith("/") or name.startswith("../") or "/../" in name or name == "..":
                raise ValueError(f"压缩包包含不安全路径：{info.filename}")
            if info.flag_bits & 0x1:
                raise ValueError("不支持加密的 zip 文件")
            if info.is_dir():
                continue
            total += info.file_size
            if total > max_total_bytes:
                raise ValueError("压缩包解压后体积过大")
            if info.compress_size and info.file_size > 0:
                if info.file_size / max(1, info.compress_size) > 200:
                    raise ValueError("压缩比异常，疑似 zip bomb")
        return infos


def extract_zip_safely(zip_path: Path, dest: Path, max_files: int = 80, max_total_bytes: int = 20 * 1024 * 1024) -> None:
    validate_zip(zip_path, max_files=max_files, max_total_bytes=max_total_bytes)
    dest.mkdir(parents=True, exist_ok=True)
    written = 0
    try:
        archive = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError) as exc:
        raise ValueError(f"不是合法的 zip 文件：{exc}") from exc
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            target = (dest / name).resolve()
            if not is_within(target, dest):
                raise ValueError(f"压缩包包含不安全路径：{info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as output:
                while True:
                    chunk = source.read(64 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_total_bytes:
                        raise ValueError("压缩包实际解压体积过大")
                    output.write(chunk)


_DANGEROUS_SKILL_PATTERNS = (
    (r"\bsubprocess\b", "subprocess"),
    (r"\bsocket\b", "socket"),
    (r"\brequests\b", "requests"),
    (r"\burllib\b", "urllib"),
    (r"\bhttpx\b", "httpx"),
    (r"\bctypes\b", "ctypes"),
    (r"\bpickle\b", "pickle"),
    (r"\beval\s*\(", "eval"),
    (r"\bexec\s*\(", "exec"),
    (r"__import__", "__import__"),
    (r"os\.system", "os.system"),
    (r"shutil\.rmtree", "shutil.rmtree"),
)


def scan_user_skill(directory: Path) -> None:
    """A best-effort static guard, not a sandbox.

    User skills are disabled by default.  When enabled, they still run in a
    subprocess; production deployments must add container isolation.
    """
    for path in directory.rglob("*.py"):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pattern, label in _DANGEROUS_SKILL_PATTERNS:
            if re.search(pattern, text):
                raise ValueError(f"用户技能包含不允许的代码模式：{label}（{path.name}）")
