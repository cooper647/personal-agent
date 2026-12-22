from __future__ import annotations

from app.services.users import create_user


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def test_chat_session_and_mock_reply(client):
    created = client.post("/api/chat/sessions", json={})
    assert created.status_code == 201, created.text
    session = created.json()
    assert session["title"] == "新对话"

    reply = client.post(
        f"/api/chat/sessions/{session['id']}/messages",
        json={"content": "你好，帮我梳理一下今天的待办"},
    )
    assert reply.status_code == 200, reply.text
    payload = reply.json()
    assert payload["messages"][0]["role"] == "user"
    assert payload["messages"][1]["role"] == "assistant"
    assert "演示模式" in payload["messages"][1]["content"]
    assert payload["session"]["title"].startswith("你好")

    sessions = client.get("/api/chat/sessions").json()
    assert any(item["id"] == session["id"] for item in sessions)
    detail = client.get(f"/api/chat/sessions/{session['id']}").json()
    assert len(detail["messages"]) == 2
    assert client.delete(f"/api/chat/sessions/{session['id']}").status_code == 204
    assert client.get(f"/api/chat/sessions/{session['id']}").status_code == 404


def test_profile_and_model_settings(client):
    profile = client.get("/api/profile").json()
    assert profile["agent_name"]
    updated = client.put(
        "/api/profile",
        json={
            "agent_name": "小专",
            "agent_persona": "你是我的个人工作助理。",
            "response_style": "先给结论。",
            "default_scene": "office",
            "memory_text": "我在做新能源出海项目。",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["agent_name"] == "小专"
    assert updated.json()["default_scene"] == "office"
    assert client.put("/api/profile", json={"default_scene": "nope"}).status_code == 400

    model = client.get("/api/settings/model")
    assert model.status_code == 200
    assert model.json()["demo_mode"] is True
    assert "api_key" not in model.json()
    tested = client.post("/api/settings/model/test")
    assert tested.status_code == 200
    assert tested.json()["ok"] is True
    assert tested.json()["mode"] == "demo"


def test_chat_sessions_are_isolated_per_member(client):
    _a, key_a = create_user("A", role="member")
    _b, key_b = create_user("B", role="member")
    created = client.post(
        "/api/chat/sessions", json={"title": "A 的对话"}, headers=_auth(key_a)
    )
    assert created.status_code == 201
    session_id = created.json()["id"]
    assert client.get("/api/chat/sessions", headers=_auth(key_b)).json() == []
    assert client.get(f"/api/chat/sessions/{session_id}", headers=_auth(key_b)).status_code == 404
    assert client.post(
        f"/api/chat/sessions/{session_id}/messages",
        json={"content": "hi"},
        headers=_auth(key_b),
    ).status_code == 404
