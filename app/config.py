"""Application configuration.

All runtime configuration is environment based so that the same image can be
moved between a personal laptop and an internal deployment (see the plan,
chapter 13).  A small, dependency-free ``.env`` reader is used instead of
pydantic-settings to keep the MVP install light.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value[:1] == value[-1:] and value[:1] in {"'", '"'}:
            value = value[1:-1]
        # Real environment variables win over the .env file.
        os.environ.setdefault(key, value)


_load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _bool(name: str, default: bool) -> bool:
    raw = _env(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class TierConfig:
    name: str
    base_url: str
    api_key: str
    model: str
    input_price: float = 0.0
    output_price: float = 0.0
    temperature: float = 0.7
    max_tokens: int = 4096
    timeout: float = 120.0
    fallbacks: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class EmbeddingConfig:
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    dim: int = 512
    timeout: float = 60.0
    price_in: float = 0.0

    @property
    def remote(self) -> bool:
        return bool(self.base_url and self.model)


@dataclass
class Settings:
    app_name: str = "Zode-Agent"
    tagline: str = "PERSONAL AGENT STUDIO"
    project_root: Path = PROJECT_ROOT
    data_dir: Path = PROJECT_ROOT / "data"
    db_path: Path = PROJECT_ROOT / "data" / "agent.db"
    demo_mode: bool = True
    demo_mode_raw: str = "auto"
    api_token: str = ""
    sync_tasks: bool = False
    max_review_rounds: int = 2
    review_threshold: float = 8.0
    review_default: bool = True
    max_task_tokens: int = 120_000
    max_upload_mb: int = 20
    allow_user_skills: bool = False
    skill_top_k: int = 4
    reasoning_planner_enabled: bool = True
    extension_skills_enabled: bool = True
    web_search_enabled: bool = True
    web_search_endpoint: str = "https://www.bing.com/search"
    web_search_timeout: float = 15.0
    web_search_max_results: int = 5
    retry_attempts: int = 3
    retry_base_delay: float = 0.8
    request_timeout: float = 120.0
    currency: str = "¥"
    host: str = "127.0.0.1"
    port: int = 8010
    tiers: dict[str, TierConfig] = field(default_factory=dict)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)

    @property
    def artifacts_dir(self) -> Path:
        return self.data_dir / "tasks"

    @property
    def knowledge_dir(self) -> Path:
        return self.data_dir / "knowledge"

    @property
    def user_skills_dir(self) -> Path:
        return self.data_dir / "skills"

    @property
    def builtin_skills_dir(self) -> Path:
        return self.project_root / "app" / "skills" / "builtin"

    @property
    def agents_config_path(self) -> Path:
        return self.project_root / "config" / "agents.yaml"

    def ensure_dirs(self) -> None:
        for path in (
            self.data_dir,
            self.artifacts_dir,
            self.knowledge_dir,
            self.user_skills_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    @property
    def provider_label(self) -> str:
        if self.demo_mode:
            return "mock"
        main = self.tiers.get("main")
        return main.model if main else "unknown"


def _parse_fallbacks() -> list[dict[str, Any]]:
    raw = _env("LLM_FALLBACKS_JSON")
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    result: list[dict[str, Any]] = []
    for item in data:
        if isinstance(item, dict) and item.get("model"):
            result.append(item)
    return result


def _build_tier(name: str, default_model: str) -> TierConfig:
    prefix = f"LLM_{name.upper()}_"
    base_url = _env(prefix + "BASE_URL") or _env("LLM_BASE_URL") or ""
    api_key = _env(prefix + "API_KEY") or _env("LLM_API_KEY") or ""
    model = _env(prefix + "MODEL") or default_model
    if name == "main":
        price_in, price_out = 2.0, 8.0
        temperature, max_tokens = 0.7, 4096
    elif name == "aux":
        price_in, price_out = 0.5, 2.0
        temperature, max_tokens = 0.2, 1600
    else:
        price_in, price_out = 0.1, 0.4
        temperature, max_tokens = 0.0, 800
    fallbacks = [
        f for f in _parse_fallbacks()
        if not f.get("tier") or f.get("tier") == name
    ]
    return TierConfig(
        name=name,
        base_url=base_url,
        api_key=api_key,
        model=model,
        input_price=_float(prefix + "PRICE_IN", price_in),
        output_price=_float(prefix + "PRICE_OUT", price_out),
        temperature=_float(prefix + "TEMPERATURE", temperature),
        max_tokens=_int(prefix + "MAX_TOKENS", max_tokens),
        timeout=_float(prefix + "TIMEOUT", _float("LLM_TIMEOUT", 120.0)),
        fallbacks=tuple(fallbacks),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    data_dir_raw = _env("AGENT_DATA_DIR")
    data_dir = Path(data_dir_raw).expanduser().resolve() if data_dir_raw else PROJECT_ROOT / "data"
    db_path = Path(_env("AGENT_DB_PATH")).expanduser().resolve() if _env("AGENT_DB_PATH") else data_dir / "agent.db"

    main_model = _env("LLM_MODEL_MAIN") or _env("LLM_MODEL") or ""
    base_url = _env("LLM_BASE_URL") or ""
    mode_raw = (_env("AGENT_DEMO_MODE", "auto") or "auto").lower()
    real_ready = bool(base_url and main_model)
    if mode_raw in {"1", "true", "yes", "on"}:
        demo = True
    elif mode_raw in {"0", "false", "no", "off"}:
        demo = False
    else:
        demo = not real_ready

    tiers = {
        "main": _build_tier("main", main_model or "gpt-4.1-mini"),
        "aux": _build_tier("aux", main_model or "gpt-4o-mini"),
        "tool": _build_tier("tool", main_model or "gpt-4o-mini"),
    }
    embedding = EmbeddingConfig(
        base_url=_env("EMBEDDING_BASE_URL", "") or "",
        api_key=_env("EMBEDDING_API_KEY", "") or "",
        model=_env("EMBEDDING_MODEL", "") or "",
        dim=_int("EMBEDDING_DIM", 512),
        timeout=_float("EMBEDDING_TIMEOUT", 60.0),
        price_in=_float("EMBEDDING_PRICE_IN", 0.0),
    )
    settings = Settings(
        app_name=_env("AGENT_APP_NAME", "Zode-Agent") or "Zode-Agent",
        tagline=_env("AGENT_TAGLINE", "PERSONAL AGENT STUDIO") or "PERSONAL AGENT STUDIO",
        data_dir=data_dir,
        db_path=db_path,
        demo_mode=demo,
        demo_mode_raw=mode_raw,
        api_token=_env("AGENT_API_TOKEN", "") or "",
        sync_tasks=_bool("AGENT_SYNC_TASKS", False),
        max_review_rounds=_int("AGENT_MAX_REVIEW_ROUNDS", 2),
        review_threshold=_float("AGENT_REVIEW_THRESHOLD", 8.0),
        review_default=_bool("AGENT_REVIEW_DEFAULT", True),
        max_task_tokens=_int("AGENT_MAX_TASK_TOKENS", 120_000),
        max_upload_mb=_int("AGENT_MAX_UPLOAD_MB", 20),
        allow_user_skills=_bool("AGENT_ALLOW_USER_SKILLS", False),
        skill_top_k=_int("AGENT_SKILL_TOP_K", 4),
        reasoning_planner_enabled=_bool("AGENT_REASONING_PLANNER", True),
        extension_skills_enabled=_bool("AGENT_EXTENSION_SKILLS", True),
        web_search_enabled=_bool("AGENT_WEB_SEARCH_ENABLED", True),
        web_search_endpoint=_env("AGENT_WEB_SEARCH_ENDPOINT", "https://www.bing.com/search") or "https://www.bing.com/search",
        web_search_timeout=_float("AGENT_WEB_SEARCH_TIMEOUT", 15.0),
        web_search_max_results=_int("AGENT_WEB_SEARCH_MAX_RESULTS", 5),
        retry_attempts=_int("LLM_RETRY_ATTEMPTS", 3),
        retry_base_delay=_float("LLM_RETRY_BASE_DELAY", 0.8),
        request_timeout=_float("LLM_TIMEOUT", 120.0),
        currency=_env("AGENT_CURRENCY", "¥") or "¥",
        host=_env("AGENT_HOST", "127.0.0.1") or "127.0.0.1",
        port=_int("AGENT_PORT", 8010),
        tiers=tiers,
        embedding=embedding,
    )
    settings.ensure_dirs()
    return settings


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
