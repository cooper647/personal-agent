"""Scoring helpers for the small evaluation set."""
from __future__ import annotations

import json
from typing import Any


def score_task(
    detail: dict[str, Any],
    expected_keywords: list[str],
    expected_kind: str,
) -> dict[str, Any]:
    text = json.dumps(detail.get("final_draft") or {}, ensure_ascii=False)
    for artifact in detail.get("artifacts") or []:
        text += "\n" + str(artifact.get("preview") or "")
    hits = [keyword for keyword in expected_keywords if keyword in text]
    artifacts = detail.get("artifacts") or []
    return {
        "status": detail.get("status"),
        "success": detail.get("status") == "succeeded",
        "artifact_ok": any(
            artifact.get("kind") == expected_kind for artifact in artifacts
        ),
        "artifact_count": len(artifacts),
        "quality_score": detail.get("quality_score"),
        "revision_rounds": detail.get("revision_rounds", 0),
        "tokens": detail.get("total_tokens", 0),
        "cost": detail.get("total_cost", 0.0),
        "keyword_hits": hits,
        "keyword_total": len(expected_keywords),
        "keyword_rate": (
            round(len(hits) / len(expected_keywords), 3)
            if expected_keywords
            else 1.0
        ),
    }


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    if not results:
        return {
            "tasks": 0,
            "success_rate": 0.0,
            "artifact_rate": 0.0,
            "keyword_rate": 0.0,
            "avg_quality": 0.0,
            "avg_tokens": 0.0,
            "total_cost": 0.0,
        }
    quality = [
        item["quality_score"]
        for item in results
        if item.get("quality_score") is not None
    ]
    return {
        "tasks": len(results),
        "success_rate": round(
            sum(1 for item in results if item["success"]) / len(results), 3
        ),
        "artifact_rate": round(
            sum(1 for item in results if item["artifact_ok"]) / len(results), 3
        ),
        "keyword_rate": round(
            sum(item["keyword_rate"] for item in results) / len(results), 3
        ),
        "avg_quality": round(sum(quality) / len(quality), 2) if quality else 0.0,
        "avg_tokens": round(
            sum(item["tokens"] for item in results) / len(results), 1
        ),
        "total_cost": round(sum(item["cost"] for item in results), 6),
    }
