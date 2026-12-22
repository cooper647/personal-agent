from __future__ import annotations

from app.services.evaluation import score_task, summarize


def test_score_task_and_summary():
    detail = {
        "status": "succeeded",
        "quality_score": 8.5,
        "revision_rounds": 1,
        "total_tokens": 1000,
        "total_cost": 0.01,
        "final_draft": {"title": "新能源汽车出海", "sections": [{"heading": "本地化"}]},
        "artifacts": [{"kind": "presentation", "preview": "经销商"}],
    }
    score = score_task(detail, ["经销商", "本地化", "缺失"], "presentation")
    assert score["success"] is True
    assert score["artifact_ok"] is True
    assert score["keyword_rate"] == 0.667
    assert score["quality_score"] == 8.5
    summary = summarize([score])
    assert summary["tasks"] == 1
    assert summary["success_rate"] == 1.0
    assert summary["artifact_rate"] == 1.0
    assert summary["avg_quality"] == 8.5
    assert summary["avg_tokens"] == 1000.0
    assert summary["total_cost"] == 0.01


def test_score_task_handles_failure():
    score = score_task(
        {"status": "failed", "artifacts": [], "final_draft": None},
        ["a"],
        "document",
    )
    assert score["success"] is False
    assert score["artifact_ok"] is False
    assert score["keyword_rate"] == 0.0
    summary = summarize([score])
    assert summary["success_rate"] == 0.0
    assert summary["avg_quality"] == 0.0
