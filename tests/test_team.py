from __future__ import annotations

from app.database import SessionLocal
from app.models import User
from app.services.users import create_user


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def test_single_user_mode_returns_local_admin(client):
    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["name"] == "本地用户"
    assert me.json()["is_admin"] is True


def test_first_user_becomes_admin_and_enables_team_mode(client):
    created = client.post(
        "/api/users",
        json={"name": "Alice", "role": "member", "daily_token_quota": 1000},
    )
    assert created.status_code == 201, created.text
    payload = created.json()
    assert payload["user"]["role"] == "admin"
    key = payload["api_key"]

    # Once users exist, an anonymous request must be rejected.
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/me").status_code == 401

    me = client.get("/api/me", headers=_auth(key))
    assert me.status_code == 200
    assert me.json()["name"] == "Alice"
    assert me.json()["is_admin"] is True

    config = client.get("/api/config").json()
    assert config["team_mode"] is True
    assert config["api_token_required"] is True


def test_team_task_and_knowledge_isolation(client):
    _user_a, key_a = create_user("A", role="member")
    _user_b, key_b = create_user("B", role="member")
    headers_a = _auth(key_a)
    headers_b = _auth(key_b)

    created = client.post(
        "/api/tasks",
        json={"prompt": "做一份关于新能源汽车出海的 10 页 PPT"},
        headers=headers_a,
    )
    assert created.status_code == 201, created.text
    task_id = created.json()["id"]

    assert [item["id"] for item in client.get("/api/tasks", headers=headers_a).json()] == [task_id]
    assert client.get("/api/tasks", headers=headers_b).json() == []
    assert client.get(f"/api/tasks/{task_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/tasks/{task_id}/events/list", headers=headers_b).status_code == 404

    knowledge = client.post(
        "/api/knowledge/upload",
        files={"file": ("a.md", "A 的私有资料：库存周转。".encode("utf-8"), "text/markdown")},
        headers=headers_a,
    )
    assert knowledge.status_code == 201, knowledge.text
    assert len(client.get("/api/knowledge", headers=headers_a).json()) == 1
    assert client.get("/api/knowledge", headers=headers_b).json() == []
    assert client.post(
        "/api/knowledge/search",
        json={"query": "库存周转", "top_k": 3},
        headers=headers_b,
    ).json()["hits"] == []

    feedback = client.post(
        f"/api/tasks/{task_id}/feedback",
        json={"rating": 5, "adopted": True, "comment": "很好"},
        headers=headers_a,
    )
    assert feedback.status_code == 201
    assert client.post(
        f"/api/tasks/{task_id}/feedback",
        json={"rating": 1, "adopted": False},
        headers=headers_b,
    ).status_code == 404
    detail = client.get(f"/api/tasks/{task_id}", headers=headers_a).json()
    assert len(detail["feedback"]) == 1
    assert detail["feedback"][0]["comment"] == "很好"


def test_daily_quota_blocks_new_tasks(client):
    user, key = create_user("Q", role="member", daily_token_quota=0)
    headers = _auth(key)
    first = client.post(
        "/api/tasks",
        json={"prompt": "做一份关于新能源汽车出海的 10 页 PPT"},
        headers=headers,
    )
    assert first.status_code == 201
    with SessionLocal() as db:
        stored = db.get(User, user.id)
        stored.daily_token_quota = 1
        db.commit()
    second = client.post(
        "/api/tasks",
        json={"prompt": "做一份关于新能源汽车出海的 10 页 PPT"},
        headers=headers,
    )
    assert second.status_code == 429


def test_admin_can_manage_members(client):
    _admin, admin_key = create_user("Admin", role="admin")
    _member, member_key = create_user("Member", role="member")
    admin_headers = _auth(admin_key)
    member_headers = _auth(member_key)

    created = client.post(
        "/api/users",
        json={"name": "New", "role": "member", "daily_token_quota": 500},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    new_user = created.json()["user"]
    new_key = created.json()["api_key"]

    assert client.get("/api/users", headers=member_headers).status_code == 403
    assert len(client.get("/api/users", headers=admin_headers).json()) == 3

    rotated = client.post(
        f"/api/users/{new_user['id']}/rotate-key", headers=admin_headers
    )
    assert rotated.status_code == 200
    new_key_2 = rotated.json()["api_key"]
    assert client.get("/api/me", headers=_auth(new_key)).status_code == 401
    assert client.get("/api/me", headers=_auth(new_key_2)).status_code == 200

    disabled = client.patch(
        f"/api/users/{new_user['id']}",
        json={"enabled": False},
        headers=admin_headers,
    )
    assert disabled.status_code == 200
    assert client.get("/api/me", headers=_auth(new_key_2)).status_code == 401

    deleted = client.delete(f"/api/users/{new_user['id']}", headers=admin_headers)
    assert deleted.status_code == 204
    assert len(client.get("/api/users", headers=admin_headers).json()) == 2
