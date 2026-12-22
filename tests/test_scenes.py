from __future__ import annotations


def _scene_payload(scene_id: str = "marketing") -> dict:
    return {
        "id": scene_id,
        "label": "营销场景",
        "tagline": "活动 · 文案 · 增长",
        "description": "为市场活动、品牌文案与增长方案提供专家团队。",
        "examples": ["为新品发布写一份营销方案"],
        "main_name": "营销主笔",
        "main_persona": "你是资深营销策划，擅长活动设计、品牌叙事与增长转化。",
        "main_tier": "main",
        "reviewers": [
            {"name": "策略评审", "role": "strategy", "tier": "aux", "focus": "检查目标、洞察与策略逻辑。"},
            {"name": "执行评审", "role": "execution", "tier": "aux", "focus": "检查预算、排期与落地可行性。"},
        ],
        "skills": ["docx_generator", "pptx_generator"],
        "contract": "office",
    }


def test_builtin_scenes_are_listed(client):
    scenes = client.get("/api/scenes").json()
    ids = {scene["id"] for scene in scenes}
    assert {"office", "aigc", "coding", "general"} <= ids
    assert all(scene["custom"] is False for scene in scenes if scene["id"] in {"office", "aigc", "coding", "general"})


def test_custom_scene_crud_and_task(client):
    created = client.post("/api/scenes", json=_scene_payload())
    assert created.status_code == 201, created.text
    scene = created.json()
    assert scene["id"] == "marketing"
    assert scene["custom"] is True
    assert scene["contract"] == "office"
    assert scene["main_tier"] == "main"
    assert len(scene["reviewer_specs"]) == 2

    config = client.get("/api/config").json()
    assert any(item["id"] == "marketing" for item in config["scenes"])

    task = client.post(
        "/api/tasks",
        json={
            "prompt": "为新品发布制作一份 10 页 PPT，面向核心渠道商。",
            "scene": "marketing",
            "params": {"review": True},
        },
    )
    assert task.status_code == 201, task.text
    assert task.json()["status"] == "succeeded"
    assert task.json()["resolved_scene"] == "marketing"
    detail = client.get(f"/api/tasks/{task.json()['id']}").json()
    assert any(item["kind"] == "presentation" for item in detail["artifacts"])

    updated = client.patch(
        "/api/scenes/marketing",
        json={"label": "营销增长场景", "contract": "general"},
    )
    assert updated.status_code == 200
    assert updated.json()["label"] == "营销增长场景"
    assert updated.json()["contract"] == "general"
    assert any(
        item["id"] == "marketing" and item["label"] == "营销增长场景"
        for item in client.get("/api/config").json()["scenes"]
    )

    deleted = client.delete("/api/scenes/marketing")
    assert deleted.status_code == 204
    assert all(item["id"] != "marketing" for item in client.get("/api/config").json()["scenes"])


def test_scene_validation_and_builtin_protection(client):
    assert client.post("/api/scenes", json=_scene_payload("auto")).status_code == 409
    assert client.post("/api/scenes", json=_scene_payload("office")).status_code == 409
    assert client.post("/api/scenes", json=_scene_payload()).status_code == 201
    assert client.post("/api/scenes", json=_scene_payload()).status_code == 409
    assert client.patch("/api/scenes/office", json={"label": "x"}).status_code == 400
    assert client.delete("/api/scenes/office").status_code == 400
    assert client.post(
        "/api/tasks",
        json={"prompt": "做一份 PPT", "scene": "not-a-scene"},
    ).status_code == 400
