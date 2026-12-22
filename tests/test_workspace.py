from __future__ import annotations

import pytest

from app.core.workspace import WorkspaceError, list_files, read_text, resolve_root, write_text


def test_workspace_read_write_list(tmp_path):
    root = resolve_root(tmp_path)
    written = write_text(root, "notes/hello.txt", "hello 工作区")
    assert written["written"] is True
    assert read_text(root, "notes/hello.txt")["content"] == "hello 工作区"
    entries = list_files(root)
    assert any(item["path"] == "notes/hello.txt" and item["type"] == "file" for item in entries)
    assert any(item["path"] == "notes" and item["type"] == "dir" for item in entries)


def test_workspace_rejects_escape_and_sensitive_files(tmp_path):
    root = resolve_root(tmp_path)
    with pytest.raises(WorkspaceError):
        write_text(root, "../outside.txt", "no")
    with pytest.raises(WorkspaceError):
        write_text(root, ".env", "SECRET=1")
    with pytest.raises(WorkspaceError):
        read_text(root, ".git/config")
    with pytest.raises(WorkspaceError):
        read_text(root, "missing.txt")


def test_workspace_size_limit(tmp_path):
    root = resolve_root(tmp_path)
    with pytest.raises(WorkspaceError):
        write_text(root, "large.txt", "x" * 1_000_001)
