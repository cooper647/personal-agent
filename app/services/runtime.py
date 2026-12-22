"""Process-wide runtime objects (gateway, registry, knowledge base)."""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.core.gateway import LLMGateway
from app.core.orchestrator import Orchestrator
from app.rag.service import KnowledgeBase
from app.skills.registry import SkillRegistry


@lru_cache(maxsize=1)
def get_gateway() -> LLMGateway:
    return LLMGateway(get_settings())


@lru_cache(maxsize=1)
def get_knowledge() -> KnowledgeBase:
    return KnowledgeBase(get_settings(), get_gateway())


@lru_cache(maxsize=1)
def get_registry() -> SkillRegistry:
    registry = SkillRegistry(get_settings(), get_gateway())
    registry.scan()
    registry.sync_db()
    return registry


def get_orchestrator() -> Orchestrator:
    settings = get_settings()
    return Orchestrator(
        settings=settings,
        gateway=get_gateway(),
        registry=get_registry(),
        knowledge=get_knowledge(),
    )


def reload_registry() -> SkillRegistry:
    get_registry.cache_clear()
    return get_registry()


def reset_runtime() -> None:
    get_gateway.cache_clear()
    get_knowledge.cache_clear()
    get_registry.cache_clear()
