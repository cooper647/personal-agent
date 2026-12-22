from __future__ import annotations

from pathlib import Path

import pytest

from app.config import get_settings


SAMPLE_KNOWLEDGE = (
    "# 出海简报\n\n"
    "海外经销商最关心库存周转、售后确定性和用户运营能力。"
    "建议先用 90 天完成 2 家标杆经销商签约与首店运营。\n\n"
    "关键指标包括单店月均周转 ≥ 2.5 次、一次修复率 ≥ 90%。\n"
)


def _create(client, prompt: str, **params):
    response = client.post(
        "/api/tasks",
        json={"prompt": prompt, "scene": "auto", "params": params},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_config(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["demo_mode"] is True

    config = client.get("/api/config").json()
    assert config["demo_mode"] is True
    assert {scene["id"] for scene in config["scenes"]} == {
        "office",
        "aigc",
        "coding",
        "general",
    }
    assert config["api_token_required"] is False


def test_office_ppt_full_flow(client):
    task = _create(
        client,
        "做一份关于新能源汽车出海的 10 页 PPT，面向海外经销商",
        review=True,
    )
    assert task["status"] == "succeeded", task
    assert task["resolved_scene"] == "office"
    assert task["revision_rounds"] == 1
    assert task["quality_score"] == pytest.approx(8.7)

    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert len(detail["artifacts"]) == 1
    artifact = detail["artifacts"][0]
    assert artifact["kind"] == "presentation"
    assert artifact["name"].endswith(".pptx")
    download = client.get(artifact["download_url"])
    assert download.status_code == 200
    assert download.content[:2] == b"PK"

    assert len(detail["reviews"]) == 4
    assert {review["round"] for review in detail["reviews"]} == {1, 2}
    event_types = [event["type"] for event in detail["events"]]
    for expected in (
        "task.queued",
        "route.selected",
        "skills.selected",
        "draft.ready",
        "review.ready",
        "revision.done",
        "artifact.created",
        "task.completed",
    ):
        assert expected in event_types

    keys = {entry["key"] for entry in detail["blackboard"]}
    assert {"plan", "draft_v1", "draft_v2", "final"} <= keys
    assert detail["final_draft"]["title"]
    assert detail["usage"]
    assert detail["total_tokens"] > 0
    assert detail["total_tokens"] == sum(item["total_tokens"] for item in detail["usage"])


def test_fast_mode_skips_review(client):
    task = _create(
        client,
        "做一份关于绿色出行的 6 页 PPT",
        review=True,
        fast=True,
    )
    assert task["status"] == "succeeded"
    assert task["review_enabled"] is False
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert detail["reviews"] == []
    assert any(event["type"] == "review.skipped" for event in detail["events"])


def test_general_short_prompt_skips_review(client):
    task = _create(client, "解释 RAG 和微调的区别")
    assert task["status"] == "succeeded"
    assert task["resolved_scene"] == "general"
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert detail["reviews"] == []
    assert detail["artifacts"][0]["kind"] == "markdown"


@pytest.mark.parametrize(
    ("prompt", "scene", "kind"),
    [
        (
            "创作一部 3 分钟都市悬疑短剧的前三场分镜，主题是‘被遗忘的顾客’",
            "aigc",
            "storyboard",
        ),
        (
            "用 Python 写一个带 /health 和 /tasks 接口的 FastAPI 服务，包含基础测试和 README",
            "coding",
            "code",
        ),
        ("把季度经营数据整理成一份带结论的 Excel 表格", "office", "spreadsheet"),
    ],
)
def test_scene_pipelines(client, prompt, scene, kind):
    task = _create(client, prompt)
    assert task["status"] == "succeeded", task.get("error")
    assert task["resolved_scene"] == scene
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert any(artifact["kind"] == kind for artifact in detail["artifacts"])


def test_knowledge_upload_search_and_rag_citation(client):
    upload = client.post(
        "/api/knowledge/upload",
        files={"file": ("出海简报.md", SAMPLE_KNOWLEDGE.encode("utf-8"), "text/markdown")},
        data={"title": "出海简报"},
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    assert doc["chunk_count"] >= 1

    docs = client.get("/api/knowledge").json()
    assert any(item["id"] == doc["id"] for item in docs)

    search = client.post(
        "/api/knowledge/search",
        json={"query": "经销商 库存周转", "top_k": 3},
    )
    assert search.status_code == 200
    hits = search.json()["hits"]
    assert hits
    assert any("库存周转" in hit["content"] for hit in hits)

    task = _create(
        client,
        "为新能源汽车出海项目制作一份 10 页 PPT，面向海外经销商",
    )
    assert task["status"] == "succeeded"
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert detail["sources"]
    assert any(event["type"] == "knowledge.retrieved" for event in detail["events"])
    final_sections = detail["final_draft"]["sections"]
    assert any("参考资料" in section["heading"] for section in final_sections)

    deleted = client.delete(f"/api/knowledge/{doc['id']}")
    assert deleted.status_code == 204
    assert client.delete(f"/api/knowledge/{doc['id']}").status_code == 404


def test_skills_list_and_toggle(client):
    skills = client.get("/api/skills").json()
    names = {skill["name"] for skill in skills}
    assert {"pptx_generator", "docx_generator", "xlsx_generator"} <= names
    pptx = next(skill for skill in skills if skill["name"] == "pptx_generator")
    assert pptx["enabled"] is True

    disabled = client.patch(f"/api/skills/{pptx['id']}", json={"enabled": False})
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False
    from app.services.runtime import get_registry

    selected = [skill.name for skill in get_registry().select("PPT 演示", "office")]
    assert "pptx_generator" not in selected

    enabled = client.patch(f"/api/skills/{pptx['id']}", json={"enabled": True})
    assert enabled.json()["enabled"] is True


def test_user_skill_upload_is_closed_by_default(client):
    response = client.post(
        "/api/skills/upload",
        files={"file": ("skill.zip", b"not a zip", "application/zip")},
    )
    assert response.status_code == 403


def test_memory_upsert_and_delete(client):
    response = client.put(
        "/api/memory",
        json={"key": "brand_color", "value": "#112233", "scope": "user"},
    )
    assert response.status_code == 200
    assert response.json()["value"] == "#112233"
    listing = client.get("/api/memory").json()
    assert any(item["key"] == "brand_color" for item in listing)
    assert client.delete("/api/memory/brand_color").status_code == 204
    assert client.delete("/api/memory/brand_color").status_code == 404


def test_usage_and_dashboard(client):
    _create(client, "做一份关于新能源汽车出海的 10 页 PPT")
    usage = client.get("/api/usage/summary").json()
    assert usage["totals"]["tokens"] > 0
    assert usage["by_tier"]
    assert usage["by_day"]
    assert usage["recent"]

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["tasks_total"] >= 1
    assert dashboard["tasks_succeeded"] >= 1
    assert dashboard["artifacts_total"] >= 1
    assert dashboard["recent_tasks"]


def test_retry_and_delete(client):
    task = _create(client, "做一份关于新能源汽车出海的 10 页 PPT")
    retried = client.post(f"/api/tasks/{task['id']}/retry")
    assert retried.status_code == 201
    assert retried.json()["id"] != task["id"]

    deleted = client.delete(f"/api/tasks/{task['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/tasks/{task['id']}").status_code == 404
    assert client.get(f"/api/tasks/{task['id']}/events/list").status_code == 404


def test_missing_resources_return_404(client):
    assert client.get("/api/tasks/not-found").status_code == 404
    assert client.get("/api/tasks/not-found/events/list").status_code == 404
    assert client.delete("/api/knowledge/not-found").status_code == 404


def test_sse_stream_emits_events_and_end(client):
    task = _create(client, "做一份关于新能源汽车出海的 10 页 PPT")
    with client.stream("GET", f"/api/tasks/{task['id']}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "event: task" in body
    assert "task.completed" in body
    assert "event: end" in body


def test_queued_cancel_is_atomic_and_worker_does_not_revive_task(client, monkeypatch):
    monkeypatch.setattr("app.services.task_service.submit_task", lambda task_id: None)
    response = client.post(
        "/api/tasks",
        json={"prompt": "做一份关于新能源汽车出海的 10 页 PPT", "scene": "auto"},
    )
    assert response.status_code == 201
    task = response.json()
    assert task["status"] == "queued"

    canceled = client.post(f"/api/tasks/{task['id']}/cancel")
    assert canceled.status_code == 200
    assert canceled.json()["status"] == "canceled"

    # A worker that starts late must lose the atomic queued -> running claim.
    from app.services.runtime import get_orchestrator

    get_orchestrator().run(task["id"])
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert detail["status"] == "canceled"
    assert not any(event["type"] == "task.started" for event in detail["events"])
    assert sum(1 for event in detail["events"] if event["type"] == "task.canceled") == 1
    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204


def test_worker_setup_failure_marks_task_failed(client, monkeypatch):
    monkeypatch.setattr("app.services.task_service.submit_task", lambda task_id: None)
    task = client.post(
        "/api/tasks",
        json={"prompt": "做一份关于新能源汽车出海的 10 页 PPT", "scene": "auto"},
    ).json()
    import app.services.tasks as tasks_service

    def explode():
        raise RuntimeError("orchestrator setup boom")

    monkeypatch.setattr(tasks_service, "get_orchestrator", explode)
    tasks_service.run_task(task["id"])
    detail = client.get(f"/api/tasks/{task['id']}").json()
    assert detail["status"] == "failed"
    assert "boom" in detail["error"]
    assert any(event["type"] == "task.failed" for event in detail["events"])
