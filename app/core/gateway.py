"""Unified LLM gateway.

Responsibilities (plan chapter 2): provider abstraction, tiered routing,
retries, fallbacks, token/cost metering and per-task budget checks.  Business
code never talks to a vendor SDK directly.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator
from urllib.parse import urlparse

import httpx
from sqlalchemy import func, select

from app.config import Settings, TierConfig
from app.core.jsonutil import extract_json
from app.core.mock_llm import MockLLM, estimate_tokens
from app.core.quota import utc_day_start
from app.database import SessionLocal
from app.models import Task, UsageRecord, User

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


class BudgetExceeded(LLMError):
    pass


class LLMFormatError(LLMError):
    def __init__(self, message: str, content: str = ""):
        super().__init__(message)
        self.content = content


class RetryableError(Exception):
    pass


class NonRetryableError(Exception):
    pass


@dataclass
class LLMResponse:
    content: str
    parsed: Any | None
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost: float
    latency_ms: int


def _join_url(base_url: str, suffix: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith(suffix):
        return base
    if base.endswith("/v1"):
        return base + suffix
    return base + "/v1" + suffix


def _extra_headers() -> dict[str, str]:
    raw = os.environ.get("LLM_EXTRA_HEADERS_JSON")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


class LLMGateway:
    def __init__(
        self,
        settings: Settings,
        session_factory=SessionLocal,
        http_client: httpx.Client | None = None,
        mock: MockLLM | None = None,
    ):
        self.settings = settings
        self.session_factory = session_factory
        self._http = http_client
        self.mock = mock or MockLLM()
        self._budget_lock = threading.Lock()
        self._reservations: dict[str, int] = {}

    # ------------------------------------------------------------------ public
    def chat(
        self,
        messages: list[dict[str, Any]],
        tier: str = "main",
        agent: str = "agent",
        task_id: str | None = None,
        want_json: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
        meta: dict[str, Any] | None = None,
    ) -> LLMResponse:
        config = self.settings.tiers.get(tier)
        if config is None:
            raise LLMError(f"未知模型档位：{tier}")
        estimate = sum(
            estimate_tokens(str(m.get("content", ""))) for m in messages
        ) + int(max_tokens or config.max_tokens)
        with self._reserve_budget(task_id, estimate):
            if self.settings.demo_mode:
                return self._chat_mock(
                    messages, tier, agent, task_id, want_json, meta
                )

            candidates: list[TierConfig] = [config]
            for fallback in config.fallbacks:
                candidates.append(self._fallback_config(config, fallback))

            errors: list[str] = []
            attempts = max(1, self.settings.retry_attempts)
            for candidate in candidates:
                for attempt in range(attempts):
                    try:
                        return self._chat_remote(
                            candidate,
                            messages,
                            agent=agent,
                            task_id=task_id,
                            want_json=want_json,
                            temperature=temperature,
                            max_tokens=max_tokens,
                        )
                    except RetryableError as exc:
                        errors.append(f"{candidate.model}: {exc}")
                        if attempt < attempts - 1:
                            delay = self.settings.retry_base_delay * (2 ** attempt)
                            if delay > 0:
                                time.sleep(delay)
                    except NonRetryableError as exc:
                        errors.append(f"{candidate.model}: {exc}")
                        break
            raise LLMError("LLM 调用失败：" + " | ".join(errors[-4:]))

    def embed(
        self,
        texts: list[str],
        task_id: str | None = None,
        agent: str = "embedding",
    ) -> list[list[float]]:
        if not texts:
            return []
        cfg = self.settings.embedding
        if not cfg.remote:
            from app.rag.embeddings import local_embed

            return [local_embed(text, cfg.dim) for text in texts]

        estimate = sum(estimate_tokens(text) for text in texts)
        with self._reserve_budget(task_id, estimate):
            url = _join_url(cfg.base_url, "/embeddings")
            headers = {"Content-Type": "application/json"}
            if cfg.api_key:
                headers["Authorization"] = f"Bearer {cfg.api_key}"
            headers.update(_extra_headers())
            body = {"model": cfg.model, "input": texts}
            started = time.perf_counter()
            try:
                client = self._http or httpx.Client(timeout=cfg.timeout)
                try:
                    response = client.post(url, json=body, headers=headers, timeout=cfg.timeout)
                finally:
                    if self._http is None:
                        client.close()
            except httpx.HTTPError as exc:
                raise LLMError(f"Embedding 调用失败：{exc}") from exc
            if response.status_code >= 400:
                raise LLMError(f"Embedding 调用失败：HTTP {response.status_code} {response.text[:300]}")
            try:
                data = response.json()
                items = sorted(data["data"], key=lambda item: item.get("index", 0))
                vectors = [item["embedding"] for item in items]
            except (KeyError, TypeError, ValueError) as exc:
                raise LLMError("Embedding 响应格式不合法") from exc
            latency_ms = int((time.perf_counter() - started) * 1000)
            usage = data.get("usage") or {}
            tokens = int(usage.get("total_tokens") or usage.get("prompt_tokens") or 0)
            cost = round(tokens * cfg.price_in / 1_000_000, 6)
            self._record_usage(
                task_id=task_id,
                agent=agent,
                tier="tool",
                model=cfg.model,
                provider=urlparse(cfg.base_url).netloc or "embedding",
                input_tokens=tokens,
                output_tokens=0,
                total_tokens=tokens,
                cost=cost,
                latency_ms=latency_ms,
            )
            return vectors

    # ------------------------------------------------------------------ internal
    def _used_tokens(self, task_id: str) -> int:
        try:
            with self.session_factory() as db:
                used = db.scalar(
                    select(func.coalesce(func.sum(UsageRecord.total_tokens), 0)).where(
                        UsageRecord.task_id == task_id
                    )
                )
            return int(used or 0)
        except Exception:  # pragma: no cover - metering must not break a task
            logger.exception("budget check failed for task %s", task_id)
            return 0

    @contextmanager
    def _reserve_budget(self, task_id: str | None, estimate: int) -> Iterator[None]:
        """In-process reservation so parallel reviewers cannot overspend.

        This is intentionally conservative: ``estimate`` includes the output
        budget.  It is process-local; multi-worker deployments need a shared
        limiter (Redis/DB) in front of the gateway.
        """
        if not task_id or self.settings.max_task_tokens <= 0:
            yield
            return
        estimate = max(0, int(estimate))
        with self._budget_lock:
            used = self._used_tokens(task_id)
            reserved = self._reservations.get(task_id, 0)
            if used + reserved >= self.settings.max_task_tokens or (
                used + reserved + estimate > self.settings.max_task_tokens
            ):
                raise BudgetExceeded(
                    f"任务已达到 token 预算上限（{self.settings.max_task_tokens}），停止继续调用模型。"
                )
            if task_id:
                with self.session_factory() as db:
                    task = db.get(Task, task_id)
                    if task is not None and task.owner_id:
                        user = db.get(User, task.owner_id)
                        if user is not None and user.daily_token_quota > 0:
                            daily_used = db.scalar(
                                select(
                                    func.coalesce(
                                        func.sum(UsageRecord.total_tokens), 0
                                    )
                                )
                                .join(Task, Task.id == UsageRecord.task_id)
                                .where(
                                    Task.owner_id == task.owner_id,
                                    UsageRecord.created_at >= utc_day_start(),
                                )
                            )
                            if (
                                int(daily_used or 0) + estimate
                                > user.daily_token_quota
                            ):
                                raise BudgetExceeded(
                                    "用户每日 token 配额不足，停止继续调用模型。"
                                )
            self._reservations[task_id] = reserved + estimate
        try:
            yield
        finally:
            with self._budget_lock:
                remaining = self._reservations.get(task_id, 0) - estimate
                if remaining > 0:
                    self._reservations[task_id] = remaining
                else:
                    self._reservations.pop(task_id, None)

    def _chat_mock(
        self,
        messages: list[dict[str, Any]],
        tier: str,
        agent: str,
        task_id: str | None,
        want_json: bool,
        meta: dict[str, Any] | None,
    ) -> LLMResponse:
        started = time.perf_counter()
        content = self.mock.complete(tier, messages, meta=meta, want_json=want_json)
        input_tokens = sum(
            estimate_tokens(str(m.get("content", ""))) for m in messages
        )
        output_tokens = estimate_tokens(content)
        latency_ms = int((time.perf_counter() - started) * 1000)
        parsed = None
        if want_json:
            try:
                parsed = extract_json(content)
            except ValueError as exc:
                raise LLMFormatError(f"模型返回的 JSON 无法解析：{exc}", content) from exc
        self._record_usage(
            task_id=task_id,
            agent=agent,
            tier=tier,
            model=f"mock-{tier}",
            provider="mock",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost=0.0,
            latency_ms=latency_ms,
        )
        return LLMResponse(
            content=content,
            parsed=parsed,
            model=f"mock-{tier}",
            provider="mock",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            cost=0.0,
            latency_ms=latency_ms,
        )

    def _fallback_config(self, base: TierConfig, fallback: dict[str, Any]) -> TierConfig:
        return TierConfig(
            name=base.name,
            base_url=str(fallback.get("base_url") or base.base_url),
            api_key=str(fallback.get("api_key") or base.api_key),
            model=str(fallback.get("model")),
            input_price=float(fallback.get("input_price", base.input_price)),
            output_price=float(fallback.get("output_price", base.output_price)),
            temperature=base.temperature,
            max_tokens=base.max_tokens,
            timeout=base.timeout,
        )

    def _chat_remote(
        self,
        config: TierConfig,
        messages: list[dict[str, Any]],
        agent: str,
        task_id: str | None,
        want_json: bool,
        temperature: float | None,
        max_tokens: int | None,
    ) -> LLMResponse:
        url = _join_url(config.base_url, "/chat/completions")
        headers = {"Content-Type": "application/json"}
        if config.api_key:
            headers["Authorization"] = f"Bearer {config.api_key}"
        headers.update(_extra_headers())
        body: dict[str, Any] = {
            "model": config.model,
            "messages": messages,
            "temperature": config.temperature if temperature is None else temperature,
            "max_tokens": config.max_tokens if max_tokens is None else max_tokens,
            "stream": False,
        }
        if want_json:
            body["response_format"] = {"type": "json_object"}

        started = time.perf_counter()
        client = self._http or httpx.Client(timeout=config.timeout)
        try:
            try:
                response = client.post(url, json=body, headers=headers, timeout=config.timeout)
                if (
                    response.status_code == 400
                    and "response_format" in body
                    and "response_format" in response.text.lower()
                ):
                    # Some OpenAI-compatible providers do not implement JSON mode.
                    body.pop("response_format", None)
                    response = client.post(url, json=body, headers=headers, timeout=config.timeout)
            finally:
                if self._http is None:
                    client.close()
        except httpx.TimeoutException as exc:
            raise RetryableError(f"请求超时：{exc}") from exc
        except httpx.HTTPError as exc:
            raise RetryableError(f"网络错误：{exc}") from exc

        if response.status_code in {408, 409, 425, 429} or response.status_code >= 500:
            raise RetryableError(f"HTTP {response.status_code} {response.text[:200]}")
        if response.status_code >= 400:
            raise NonRetryableError(f"HTTP {response.status_code} {response.text[:300]}")

        try:
            data = response.json()
            choice = data["choices"][0]
            message = choice.get("message") or {}
            content = message.get("content")
            if isinstance(content, list):
                content = "".join(
                    str(part.get("text", "")) for part in content if isinstance(part, dict)
                )
            if not content:
                content = message.get("reasoning_content") or ""
            if not content:
                raise ValueError("empty content")
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise RetryableError(f"响应格式不合法：{exc}") from exc

        usage = data.get("usage") or {}
        input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or input_tokens + output_tokens)
        if not input_tokens:
            input_tokens = sum(estimate_tokens(str(m.get("content", ""))) for m in messages)
        if not output_tokens:
            output_tokens = estimate_tokens(content)
        if not total_tokens:
            total_tokens = input_tokens + output_tokens
        cost = round(
            input_tokens * config.input_price / 1_000_000
            + output_tokens * config.output_price / 1_000_000,
            6,
        )
        latency_ms = int((time.perf_counter() - started) * 1000)
        provider = urlparse(config.base_url).netloc or "openai-compatible"
        self._record_usage(
            task_id=task_id,
            agent=agent,
            tier=config.name,
            model=config.model,
            provider=provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            cost=cost,
            latency_ms=latency_ms,
        )
        parsed = None
        if want_json:
            try:
                parsed = extract_json(content)
            except ValueError as exc:
                raise LLMFormatError(f"模型返回的 JSON 无法解析：{exc}", content) from exc
        return LLMResponse(
            content=content,
            parsed=parsed,
            model=config.model,
            provider=provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            cost=cost,
            latency_ms=latency_ms,
        )

    def _record_usage(
        self,
        task_id: str | None,
        agent: str,
        tier: str,
        model: str,
        provider: str,
        input_tokens: int,
        output_tokens: int,
        total_tokens: int,
        cost: float,
        latency_ms: int,
    ) -> None:
        try:
            with self.session_factory() as db:
                db.add(
                    UsageRecord(
                        task_id=task_id,
                        agent=agent,
                        tier=tier,
                        model=model,
                        provider=provider,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        total_tokens=total_tokens,
                        cost=cost,
                        latency_ms=latency_ms,
                    )
                )
                db.commit()
        except Exception:  # pragma: no cover - metering must not break a task
            logger.exception("failed to record usage")
