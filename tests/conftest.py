from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

_TEST_DATA = Path(tempfile.mkdtemp(prefix="agent-platform-tests-"))
os.environ["AGENT_DATA_DIR"] = str(_TEST_DATA)
os.environ["AGENT_DEMO_MODE"] = "true"
os.environ["AGENT_SYNC_TASKS"] = "true"
os.environ["AGENT_API_TOKEN"] = ""
os.environ["AGENT_MAX_REVIEW_ROUNDS"] = "2"
os.environ["LLM_RETRY_BASE_DELAY"] = "0"

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import reset_db
from app.main import app
from app.services.runtime import reset_runtime


@pytest.fixture(autouse=True)
def clean_state():
    settings = get_settings()
    reset_runtime()
    reset_db()
    for name in ("tasks", "knowledge", "skills", "tmp"):
        path = settings.data_dir / name
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True, exist_ok=True)
    yield
    reset_runtime()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client
