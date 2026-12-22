from __future__ import annotations

from app.core.agents import get_agent_config
from app.core.router import SceneRouter
from app.core.routing_rules import heuristic_route
from app.services.runtime import get_gateway


def make_router() -> SceneRouter:
    return SceneRouter(get_gateway(), get_agent_config())


def test_rule_routing_prefers_keywords_and_extensions():
    router = make_router()
    office = router.route("做一份关于新能源汽车出海的 10 页 PPT")
    assert office.scene == "office"
    assert office.method == "rule"
    assert office.confidence >= 0.55

    coding = router.route("用 Python 写一个 FastAPI 接口服务")
    assert coding.scene == "coding"
    assert coding.method == "rule"

    aigc = router.route("创作一部短剧的前三场分镜")
    assert aigc.scene == "aigc"
    assert aigc.method == "rule"

    by_file = router.route("帮我处理这个文件", filename="main.py")
    assert by_file.scene == "coding"
    assert by_file.method == "rule"


def test_manual_scene_wins():
    decision = make_router().route("做一份 PPT", scene="aigc")
    assert decision.scene == "aigc"
    assert decision.method == "manual"
    assert decision.confidence == 1.0


def test_ambiguous_prompt_uses_tool_router_and_general_fallback():
    decision = make_router().route(
        "比较三种个人知识管理工具的适用场景，并给出一个两周内可执行的选型验证方案。"
    )
    assert decision.scene == "general"
    assert decision.method == "llm"


def test_heuristic_route_does_not_over_trigger_office_on_plan_word():
    scene, confidence, _reason = heuristic_route(
        "比较三种个人知识管理工具的适用场景，并给出一个选型验证方案。"
    )
    assert scene == "general"
    assert confidence < 0.55
