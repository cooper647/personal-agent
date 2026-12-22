from __future__ import annotations

import asyncio
from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi import HTTPException

from app.api.uploads import read_upload_limited
from app.core.security import (
    ensure_within,
    extract_zip_safely,
    safe_filename,
    scan_user_skill,
    validate_hex_color,
    validate_zip,
)


def test_safe_filename_and_color():
    assert safe_filename("../../报告.docx") == "报告.docx"
    assert safe_filename("a/b:c*.pptx") == "b_c_.pptx"
    assert validate_hex_color("#112233") == "#112233"
    assert validate_hex_color("not-a-color") == "#C8452D"


def test_ensure_within_rejects_traversal(tmp_path: Path):
    base = tmp_path / "base"
    base.mkdir()
    assert ensure_within(base / "ok.txt", base) == (base / "ok.txt").resolve()
    with pytest.raises(ValueError):
        ensure_within(base / ".." / "escape.txt", base)


def test_zip_traversal_is_rejected(tmp_path: Path):
    archive_path = tmp_path / "evil.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("../evil.txt", "bad")
    with pytest.raises(ValueError):
        validate_zip(archive_path)
    with pytest.raises(ValueError):
        extract_zip_safely(archive_path, tmp_path / "out")


def test_bad_zip_is_reported_as_value_error(tmp_path: Path):
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"this is not a zip")
    with pytest.raises(ValueError):
        validate_zip(broken)
    with pytest.raises(ValueError):
        extract_zip_safely(broken, tmp_path / "out")


def test_read_upload_limited_rejects_early():
    class FakeUpload:
        def __init__(self, data: bytes):
            self.data = data
            self.position = 0

        async def read(self, size: int = -1) -> bytes:
            chunk = self.data[self.position : self.position + size]
            self.position += len(chunk)
            return chunk

    result = asyncio.run(read_upload_limited(FakeUpload(b"abcdef"), 6))
    assert result == b"abcdef"
    with pytest.raises(HTTPException) as error:
        asyncio.run(read_upload_limited(FakeUpload(b"abcdefg"), 6))
    assert error.value.status_code == 413


def test_scan_user_skill_rejects_dangerous_code(tmp_path: Path):
    safe_dir = tmp_path / "safe"
    safe_dir.mkdir()
    (safe_dir / "skill.py").write_text("print('ok')\n", encoding="utf-8")
    scan_user_skill(safe_dir)

    unsafe_dir = tmp_path / "unsafe"
    unsafe_dir.mkdir()
    (unsafe_dir / "skill.py").write_text("import subprocess\nsubprocess.run(['ls'])\n", encoding="utf-8")
    with pytest.raises(ValueError):
        scan_user_skill(unsafe_dir)
