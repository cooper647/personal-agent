"""Scene routing: manual > file extension / keywords > TOOL-tier classifier."""
from __future__ import annotations

from dataclasses import dataclass

from app.core.agents import AgentConfig
from app.core.gateway import BudgetExceeded, LLMGateway, LLMError
from app.core.jsonutil import extract_json_object
from app.core.prompts import build_route_messages
from app.core.routing_rules import heuristic_route


@dataclass
class RouteDecision:
    scene: str
    method: str
    confidence: float
    reason: str
    task_type: str = ""


class SceneRouter:
    def __init__(self, gateway: LLMGateway, agent_config: AgentConfig):
        self.gateway = gateway
        self.agent_config = agent_config
        self.allowed = set(agent_config.scenes)

    def route(
        self,
        prompt: str,
        scene: str = "auto",
        task_id: str | None = None,
        filename: str | None = None,
    ) -> RouteDecision:
        if scene and scene != "auto" and scene in self.allowed:
            return RouteDecision(
                scene=scene,
                method="manual",
                confidence=1.0,
                reason="用户在前端手动指定场景",
                task_type=self.agent_config.get(scene).label,
            )

        if filename:
            lower = filename.lower()
            for ext, mapped in (
                (".py", "coding"), (".js", "coding"), (".ts", "coding"),
                (".java", "coding"), (".go", "coding"), (".sql", "coding"),
                (".docx", "office"), (".pptx", "office"), (".xlsx", "office"),
                (".pdf", "office"), (".csv", "office"),
            ):
                if lower.endswith(ext):
                    return RouteDecision(
                        scene=mapped,
                        method="rule",
                        confidence=0.9,
                        reason=f"检测到文件后缀 {ext}",
                        task_type=self.agent_config.get(mapped).label,
                    )

        scene_hit, confidence, reason = heuristic_route(prompt)
        if scene_hit in self.allowed and confidence >= 0.55:
            return RouteDecision(
                scene=scene_hit,
                method="rule",
                confidence=confidence,
                reason=reason,
                task_type=self.agent_config.get(scene_hit).label,
            )

        try:
            response = self.gateway.chat(
                build_route_messages(prompt, self.agent_config.list()),
                tier="tool",
                agent="场景路由",
                task_id=task_id,
                want_json=True,
                temperature=0.0,
                max_tokens=400,
                meta={"stage": "route", "prompt": prompt},
            )
            payload = response.parsed or extract_json_object(response.content)
            if not isinstance(payload, dict):
                raise ValueError("路由结果必须是 JSON 对象")
            mapped = str(payload.get("scene") or "general")
            if mapped not in self.allowed:
                mapped = "general"
            return RouteDecision(
                scene=mapped,
                method="llm",
                confidence=float(payload.get("confidence") or 0.5),
                reason=str(payload.get("reason") or "小模型分类"),
                task_type=str(payload.get("task") or self.agent_config.get(mapped).label),
            )
        except BudgetExceeded:
            raise
        except (LLMError, ValueError, TypeError, AttributeError):
            return RouteDecision(
                scene="general",
                method="fallback",
                confidence=0.4,
                reason="规则未命中且分类模型不可用，降级到通用场景",
                task_type="通用分析",
            )
