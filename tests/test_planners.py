from __future__ import annotations


def test_planner_skills_are_registered(client):
    skills = client.get("/api/skills").json()
    names = {skill["name"] for skill in skills}
    assert {
        "office_planner",
        "aigc_planner",
        "coding_planner",
        "reasoning_planner",
        "signature_planner",
    } <= names


def test_office_task_writes_reasoning_plan(client):
    created = client.post(
        "/api/tasks",
        json={
            "prompt": "为新能源汽车出海项目制作一份 6 页 PPT，面向海外经销商。",
            "scene": "office",
            "params": {"review": False, "fast": False},
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["status"] == "succeeded"
    detail = client.get(f"/api/tasks/{task['id']}").json()
    keys = {entry["key"] for entry in detail["blackboard"]}
    assert "reasoning_plan" in keys
    event_types = [event["type"] for event in detail["events"]]
    assert "reasoning.plan" in event_types
    assert "office_planner" in detail["skills_used"]
    assert "reasoning_planner" in detail["skills_used"]
    assert "signature_planner" in detail["skills_used"]
    plan = next(
        entry["value"]
        for entry in detail["blackboard"]
        if entry["key"] == "reasoning_plan"
    )
    assert plan["signature"]["big_idea"]
    assert plan["signature"]["wow_moment"]
    assert plan["signature"]["anti_patterns"]
