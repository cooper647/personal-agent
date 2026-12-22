from __future__ import annotations

import json
from dataclasses import replace

import httpx
import pytest
from sqlalchemy import select

from app.config import EmbeddingConfig, TierConfig, get_settings
from app.core.gateway import BudgetExceeded, LLMFormatError, LLMGateway
from app.database import SessionLocal
from app.models import UsageRecord, new_id
from app.models import Task


def make_settings(**overrides):
    base = get_settings()
    tiers = {
        name: TierConfig(
            name=name,
            base_url="https://example.test/v1",
            api_key="test-key",
            model="primary",
            fallbacks=({"model": "fallback"},),
            max_tokens=200,
        )
        for name in ("main", "aux", "tool")
    }
    kwargs = dict(
        demo_mode=False,
        retry_attempts=2,
        retry_base_delay=0.0,
        max_task_tokens=1000,
        tiers=tiers,
    )
    kwargs.update(overrides)
    return replace(base, **kwargs)


def _success(content: str = "ok") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        },
    )


def test_retry_then_success():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body["model"])
        if len(calls) == 1:
            return httpx.Response(500, json={"error": "temporary"})
        return _success()

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = LLMGateway(make_settings(), http_client=client)
    response = gateway.chat(
        [{"role": "user", "content": "hi"}], tier="main", agent="test"
    )
    assert response.model == "primary"
    assert response.content == "ok"
    assert calls == ["primary", "primary"]
    with SessionLocal() as db:
        records = list(db.scalars(select(UsageRecord)).all())
        assert len(records) == 1
        assert records[0].total_tokens == 15
        assert records[0].task_id is None


def test_fallback_after_retries():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body["model"])
        if body["model"] == "primary":
            return httpx.Response(503, json={"error": "down"})
        return _success("fallback-ok")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = LLMGateway(make_settings(), http_client=client)
    response = gateway.chat([{"role": "user", "content": "hi"}], tier="main", agent="test")
    assert response.model == "fallback"
    assert response.content == "fallback-ok"
    assert calls == ["primary", "primary", "fallback"]


def test_json_format_error_is_reported_and_metered():
    def handler(_request: httpx.Request) -> httpx.Response:
        return _success("this is not json")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = LLMGateway(make_settings(), http_client=client)
    with pytest.raises(LLMFormatError):
        gateway.chat(
            [{"role": "user", "content": "hi"}],
            tier="main",
            agent="test",
            want_json=True,
        )
    with SessionLocal() as db:
        assert len(list(db.scalars(select(UsageRecord)).all())) == 1


def test_budget_is_enforced():
    settings = make_settings(max_task_tokens=10)
    task_id = new_id()
    with SessionLocal() as db:
        db.add(Task(id=task_id, prompt="budget", title="budget", status="running"))
        db.add(
            UsageRecord(
                task_id=task_id,
                agent="test",
                tier="main",
                model="primary",
                provider="test",
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
            )
        )
        db.commit()
    gateway = LLMGateway(settings)
    with pytest.raises(BudgetExceeded):
        gateway.chat(
            [{"role": "user", "content": "hi"}],
            tier="main",
            agent="test",
            task_id=task_id,
        )


def test_reservation_reduces_available_budget():
    settings = make_settings(max_task_tokens=100)
    task_id = new_id()
    with SessionLocal() as db:
        db.add(Task(id=task_id, prompt="reserve", title="reserve", status="running"))
        db.commit()
    gateway = LLMGateway(settings)
    with gateway._reserve_budget(task_id, 60):
        with pytest.raises(BudgetExceeded):
            gateway.chat(
                [{"role": "user", "content": "hi"}],
                tier="main",
                agent="test",
                task_id=task_id,
            )


def test_embedding_usage_is_attributed_to_task():
    task_id = new_id()
    with SessionLocal() as db:
        db.add(Task(id=task_id, prompt="embed", title="embed", status="running"))
        db.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/embeddings")
        return httpx.Response(
            200,
            json={
                "data": [{"index": 0, "embedding": [0.1, 0.2]}],
                "usage": {"prompt_tokens": 1000, "total_tokens": 1000},
            },
        )

    settings = make_settings(
        embedding=EmbeddingConfig(
            base_url="https://example.test/v1",
            model="embed",
            price_in=1.0,
        )
    )
    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = LLMGateway(settings, http_client=client)
    assert gateway.embed(["hello"], task_id=task_id) == [[0.1, 0.2]]
    with SessionLocal() as db:
        record = db.scalar(select(UsageRecord).where(UsageRecord.task_id == task_id))
        assert record is not None
        assert record.agent == "embedding"
        assert record.total_tokens == 1000
        assert record.cost == pytest.approx(0.001)
