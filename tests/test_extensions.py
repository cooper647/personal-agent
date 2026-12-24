from __future__ import annotations


def _create(client, prompt: str, scene: str):
    response = client.post(
        "/api/tasks",
        json={
            "prompt": prompt,
            "scene": scene,
            "params": {"review": False, "fast": False},
        },
    )
    assert response.status_code == 201, response.text
    task = response.json()
    assert task["status"] == "succeeded", task
    return client.get(f"/api/tasks/{task['id']}").json()


def test_extension_skills_are_registered(client):
    names = {skill["name"] for skill in client.get("/api/skills").json()}
    assert {
        "office_data_analyst",
        "office_research_brief",
        "aigc_script_writer",
        "aigc_video_prompt",
        "coding_code_review",
        "coding_security_audit",
        "coding_test_plan",
        "general_meeting_notes",
    } <= names


def test_office_data_extension_creates_extra_workbook(client):
    detail = _create(client, "把季度经营数据整理成一份带结论的 Excel 表格", "office")
    assert "office_data_analyst" in detail["skills_used"]
    assert any(artifact["kind"] == "spreadsheet" for artifact in detail["artifacts"])
    assert any(
        artifact["name"].startswith("数据分析-") for artifact in detail["artifacts"]
    )


def test_coding_security_extension_creates_report(client):
    detail = _create(
        client,
        "用 Python 写一个 FastAPI 服务，并做安全审查和测试",
        "coding",
    )
    assert "coding_security_audit" in detail["skills_used"]
    assert "coding_test_plan" in detail["skills_used"]
    assert any(artifact["kind"] == "security" for artifact in detail["artifacts"])
    assert any(artifact["kind"] == "test_plan" for artifact in detail["artifacts"])


def test_aigc_extensions_create_script_and_prompt_sheet(client):
    detail = _create(
        client,
        "创作一部都市悬疑短剧的剧本和分镜，并写出视频提示词",
        "aigc",
    )
    assert "aigc_script_writer" in detail["skills_used"]
    assert "aigc_video_prompt" in detail["skills_used"]
    assert any(artifact["kind"] == "script" for artifact in detail["artifacts"])
    assert any(artifact["kind"] == "prompt_sheet" for artifact in detail["artifacts"])


def test_general_meeting_extension(client):
    detail = _create(client, "整理一份会议纪要和行动项", "general")
    assert "general_meeting_notes" in detail["skills_used"]
    assert any(artifact["kind"] == "meeting_notes" for artifact in detail["artifacts"])
