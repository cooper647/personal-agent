from __future__ import annotations

import re


def test_chat_can_generate_office_artifact(client):
    session = client.post("/api/chat/sessions", json={}).json()
    reply = client.post(
        f"/api/chat/sessions/{session['id']}/messages",
        json={
            "content": "请生成一份 PPT，主题是测试",
            "web_search": False,
            "workspace": False,
        },
    )
    assert reply.status_code == 200, reply.text
    assistant = reply.json()["messages"][1]["content"]
    match = re.search(r"/api/chat/artifacts/[0-9a-f]+/download", assistant)
    assert match, assistant
    download = client.get(match.group(0))
    assert download.status_code == 200
    assert download.content[:2] == b"PK"


def test_chat_can_generate_guizang_html_artifact(client):
    session = client.post("/api/chat/sessions", json={}).json()
    reply = client.post(
        f"/api/chat/sessions/{session['id']}/messages",
        json={
            "content": "用归藏风格做一份网页 PPT，主题是测试",
            "web_search": False,
            "workspace": False,
        },
    )
    assert reply.status_code == 200, reply.text
    assistant = reply.json()["messages"][1]["content"]
    match = re.search(r"/api/chat/artifacts/[0-9a-f]+/download", assistant)
    assert match, assistant
    download = client.get(match.group(0))
    assert download.status_code == 200
    assert download.content.startswith(b"<!DOCTYPE html>")


def test_chat_web_search_adds_sources(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.chat_tools.search_web",
        lambda *args, **kwargs: [
            {
                "title": "Example Result",
                "url": "https://example.com/result",
                "snippet": "A search snippet.",
            }
        ],
    )
    session = client.post("/api/chat/sessions", json={}).json()
    reply = client.post(
        f"/api/chat/sessions/{session['id']}/messages",
        json={
            "content": "搜索一下 Python 3.13 的发布信息",
            "web_search": True,
            "workspace": False,
        },
    )
    assert reply.status_code == 200, reply.text
    assistant = reply.json()["messages"][1]["content"]
    assert "https://example.com/result" in assistant
    assert "参考来源" in assistant


def test_chat_weather_query_uses_prefetched_sources(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.agent.search_web",
        lambda *args, **kwargs: [
            {
                "title": "上海天气预报",
                "url": "https://weather.example/shanghai",
                "snippet": "未来 7 天天气。",
            }
        ],
    )
    monkeypatch.setattr(
        "app.services.agent.fetch_url",
        lambda *args, **kwargs: {
            "title": "上海天气预报",
            "url": "https://weather.example/shanghai",
            "text": "22日 阴 12/3℃；23日 小雨 12/8℃。",
            "truncated": False,
        },
    )
    session = client.post("/api/chat/sessions", json={}).json()
    reply = client.post(
        f"/api/chat/sessions/{session['id']}/messages",
        json={
            "content": "帮我整理一份上海最近7天的天气情况",
            "web_search": True,
            "workspace": False,
        },
    )
    assert reply.status_code == 200, reply.text
    assistant = reply.json()["messages"][1]["content"]
    assert "https://weather.example/shanghai" in assistant
    assert "参考来源" in assistant


def test_chat_workspace_toggle_is_available(client, tmp_path):
    profile = client.get("/api/profile").json()
    assert profile["workspace_root"]
    updated = client.put("/api/profile", json={"workspace_root": str(tmp_path)})
    assert updated.status_code == 200
    assert updated.json()["workspace_root"] == str(tmp_path)
