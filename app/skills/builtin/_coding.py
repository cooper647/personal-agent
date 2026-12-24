"""Small shared helpers for builtin coding extension skills."""
from __future__ import annotations

import re
from typing import Any, Iterator


def iter_files(draft: dict[str, Any]) -> Iterator[tuple[str, str, str, list[str]]]:
    for item in draft.get("files") or []:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "未命名文件")
        language = str(item.get("language") or "")
        content = str(item.get("content") or "")
        yield path, language, content, content.splitlines()


def find_lines(content: str, pattern: str) -> list[tuple[int, str]]:
    regex = re.compile(pattern)
    return [
        (line_no, line.strip())
        for line_no, line in enumerate(content.splitlines(), start=1)
        if regex.search(line)
    ]


def python_functions(content: str) -> list[tuple[str, int, int]]:
    """Return (name, 1-based start line, length) for top-level/nested defs."""
    lines = content.splitlines()
    defs: list[tuple[str, int, int]] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)def\s+(\w+)\s*\(", line)
        if match:
            defs.append((match.group(2), index, len(match.group(1))))
    results: list[tuple[str, int, int]] = []
    for position, (name, start, indent) in enumerate(defs):
        end = len(lines)
        for _name, next_start, next_indent in defs[position + 1 :]:
            if next_indent <= indent:
                end = next_start
                break
        results.append((name, start + 1, end - start))
    return results
