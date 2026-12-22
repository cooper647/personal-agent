from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api import deps
from app.config import Settings


def _request(path: str) -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": [],
            "query_string": b"",
        }
    )


def test_require_auth_accepts_header_and_limited_query_tokens(monkeypatch):
    settings = Settings(api_token="secret")
    monkeypatch.setattr(deps, "get_settings", lambda: settings)

    with pytest.raises(HTTPException) as error:
        deps.require_auth(_request("/api/tasks"), None, None, None)
    assert error.value.status_code == 401

    deps.require_auth(_request("/api/tasks"), "Bearer secret", None, None)
    deps.require_auth(_request("/api/tasks"), None, "secret", None)

    # Query tokens are only accepted for SSE and download URLs.
    deps.require_auth(_request("/api/tasks/abc/events"), None, None, "secret")
    deps.require_auth(
        _request("/api/tasks/abc/artifacts/def/download"), None, None, "secret"
    )
    with pytest.raises(HTTPException):
        deps.require_auth(_request("/api/tasks"), None, None, "secret")

    with pytest.raises(HTTPException):
        deps.require_auth(_request("/api/tasks"), "Bearer wrong", None, None)
