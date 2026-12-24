from __future__ import annotations


def test_zode_agent_branding(client):
    config = client.get("/api/config").json()
    assert config["app_name"] == "Zode-Agent"

    index = client.get("/")
    assert index.status_code == 200
    assert "Zode-Agent" in index.text
    assert "/static/logo.svg" in index.text

    logo = client.get("/static/logo.svg")
    assert logo.status_code == 200
    assert 'aria-label="Zode-Agent"' in logo.text
    assert "#0071E3" in logo.text

    favicon = client.get("/favicon.svg")
    assert favicon.status_code == 200
    assert 'aria-label="Zode-Agent"' in favicon.text

    profile = client.get("/api/profile").json()
    assert profile["agent_name"] == "Zode-Agent"
