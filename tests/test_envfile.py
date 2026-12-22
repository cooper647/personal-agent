from __future__ import annotations

from pathlib import Path

from app.core.envfile import update_env_file


def test_update_env_file_preserves_comments_and_updates_keys(tmp_path: Path):
    path = tmp_path / ".env"
    path.write_text(
        "# comment\nLLM_BASE_URL=https://old.example/v1\nOTHER=1\n",
        encoding="utf-8",
    )
    update_env_file(
        {
            "LLM_BASE_URL": "https://new.example/v1",
            "LLM_MODEL_MAIN": "deepseek-chat",
        },
        path,
    )
    text = path.read_text(encoding="utf-8")
    assert "# comment" in text
    assert "OTHER=1" in text
    assert "LLM_BASE_URL=https://new.example/v1" in text
    assert "LLM_MODEL_MAIN=deepseek-chat" in text
    assert "LLM_BASE_URL=https://old.example/v1" not in text
