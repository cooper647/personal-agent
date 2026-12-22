"""Small JSON helpers shared by the gateway, orchestrator and skills."""
from __future__ import annotations

import json
import re
from typing import Any


_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def extract_json(text: str) -> Any:
    """Parse a JSON value from an LLM response.

    Handles plain JSON, fenced JSON and the common case where a model wraps the
    object in a short explanation.  Raises ``ValueError`` if nothing parses.
    """
    if text is None:
        raise ValueError("empty response")
    raw = str(text).strip()
    if not raw:
        raise ValueError("empty response")
    if raw.startswith("```"):
        raw = _FENCE_RE.sub("", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Find the first JSON object/array and try progressively shorter suffixes.
    starts = [i for i, ch in enumerate(raw) if ch in "[{"]
    for start in starts:
        try:
            value, _end = json.JSONDecoder().raw_decode(raw[start:])
            return value
        except json.JSONDecodeError:
            continue
    raise ValueError("response does not contain valid JSON")


def extract_json_object(text: str) -> dict[str, Any]:
    value = extract_json(text)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def compact_json(value: Any, limit: int | None = None) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=2)
    if limit is not None and len(text) > limit:
        return text[:limit] + "\n…（已截断）"
    return text
