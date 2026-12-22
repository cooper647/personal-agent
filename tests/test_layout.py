from __future__ import annotations

from app.services.users import create_user


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def test_default_layout_and_save(client):
    layout = client.get("/api/layout")
    assert layout.status_code == 200
    assert layout.json()["columns"] == 12
    assert any(item["type"] == "ledger" for item in layout.json()["widgets"])

    payload = {
        "columns": 12,
        "widgets": [
            {"type": "usage", "span": 6},
            {"type": "feedback", "span": 6},
        ],
    }
    saved = client.put("/api/layout", json=payload)
    assert saved.status_code == 200
    assert client.get("/api/layout").json()["widgets"] == payload["widgets"]


def test_layout_is_isolated_per_member(client):
    _a, key_a = create_user("A", role="member")
    _b, key_b = create_user("B", role="member")
    client.put(
        "/api/layout",
        json={"columns": 12, "widgets": [{"type": "ledger", "span": 12}]},
        headers=_auth(key_a),
    )
    assert client.get("/api/layout", headers=_auth(key_a)).json()["widgets"] == [
        {"type": "ledger", "span": 12}
    ]
    b_layout = client.get("/api/layout", headers=_auth(key_b)).json()
    assert any(item["type"] == "composer" for item in b_layout["widgets"])
