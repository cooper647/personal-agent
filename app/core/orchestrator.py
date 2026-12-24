"""Main-from-review orchestration with a shared blackboard.

Flow: route -> retrieve -> select skills -> draft -> parallel AUX reviews ->
revise (bounded) -> deliver -> metering.  The orchestration is intentionally
implemented as an explicit state machine behind this interface so that it can
be swapped for LangGraph later without touching the API or skills.
"""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, update

from app.config import Settings
from app.core.agents import AgentConfig, SceneSpec, get_agent_config
from app.core.blackboard import Blackboard
from app.core.events import emit_event
from app.core.gateway import (
    BudgetExceeded,
    LLMGateway,
    LLMFormatError,
    LLMResponse,
)
from app.core.jsonutil import extract_json_object
from app.core.prompts import (
    build_draft_messages,
    build_plan_messages,
    build_review_messages,
    repair_messages,
)
from app.core.router import RouteDecision, SceneRouter
from app.core.security import ensure_within, validate_hex_color
from app.database import SessionLocal
from app.models import Artifact, Memory, Review, Task, UsageRecord, utcnow_iso
from app.rag.service import KnowledgeBase
from app.skills.base import SkillContext
from app.skills.builtin._common import normalize_sections
from app.skills.registry import SkillError, SkillManifest, SkillRegistry

logger = logging.getLogger(__name__)

TERMINAL = {"succeeded", "failed", "canceled"}


class TaskCanceled(Exception):
    pass


class TaskStopped(Exception):
    """The task disappeared or reached a terminal state owned by someone else."""


class Orchestrator:
    def __init__(
        self,
        settings: Settings,
        gateway: LLMGateway,
        registry: SkillRegistry,
        knowledge: KnowledgeBase,
        agent_config: AgentConfig | None = None,
    ):
        self.settings = settings
        self.gateway = gateway
        self.registry = registry
        self.knowledge = knowledge
        self.agent_config = agent_config or get_agent_config()
        self.router = SceneRouter(gateway, self.agent_config)

    # ------------------------------------------------------------------ lifecycle
    def run(self, task_id: str) -> None:
        started = time.perf_counter()
        task: Task | None = None
        scene: SceneSpec | None = None
        draft: dict[str, Any] | None = None
        selected: list[SkillManifest] = []
        knowledge: list[dict[str, Any]] = []
        preferences: dict[str, Any] = {}
        final_score: float | None = None
        revision_rounds = 0
        try:
            task = self._claim_task(task_id)
            if task is None:
                return

            emit_event(
                task_id,
                "task.started",
                "任务开始执行",
                {"provider": self.settings.provider_label, "demo_mode": self.settings.demo_mode},
            )
            workspace = self._workspace(task_id)
            outputs = workspace / "outputs"
            outputs.mkdir(parents=True, exist_ok=True)
            (workspace / "work").mkdir(parents=True, exist_ok=True)

            decision = self._route(task)
            scene = self.agent_config.get(decision.scene)
            self._update_task(
                task_id,
                resolved_scene=scene.id,
                route_method=decision.method,
                route_confidence=decision.confidence,
                route_reason=decision.reason,
            )
            emit_event(
                task_id,
                "route.selected",
                f"路由到 {scene.label}（{decision.method}，置信度 {decision.confidence:.2f}）",
                {
                    "scene": scene.id,
                    "scene_label": scene.label,
                    "method": decision.method,
                    "confidence": decision.confidence,
                    "reason": decision.reason,
                    "task_type": decision.task_type,
                },
            )

            knowledge = self._retrieve(task)
            if knowledge:
                bb = Blackboard(task_id)
                bb.write("sources", knowledge, "资料库")
                emit_event(
                    task_id,
                    "knowledge.retrieved",
                    f"从资料库检索到 {len(knowledge)} 条参考",
                    {
                        "count": len(knowledge),
                        "hits": [
                            {
                                "title": item.get("title"),
                                "doc_id": item.get("doc_id"),
                                "score": item.get("score"),
                                "snippet": (item.get("content") or "")[:180],
                            }
                            for item in knowledge
                        ],
                    },
                )

            selected = self.registry.select(
                task.prompt,
                scene.contract,
                top_k=self.settings.skill_top_k,
                task_id=task_id,
            )
            # A custom scene may explicitly declare skills that live outside
            # its contract's default scene list.
            for skill_name in scene.skills:
                manifest = self.registry.get(skill_name)
                if (
                    manifest is not None
                    and manifest.enabled
                    and all(item.name != manifest.name for item in selected)
                ):
                    selected.append(manifest)
            # Scene-specific planners + the universal reasoning planner are
            # advisory skills: they shape the plan/draft prompt but are not
            # executed as file-producing deliverable skills.
            for planner_name in (
                f"{scene.contract}_planner",
                "signature_planner",
                "reasoning_planner",
            ):
                manifest = self.registry.get(planner_name)
                if (
                    manifest is not None
                    and manifest.enabled
                    and all(item.name != manifest.name for item in selected)
                ):
                    selected.append(manifest)
            if self.settings.extension_skills_enabled:
                prompt_lower = task.prompt.lower()
                for skill in self.registry.list():
                    if (
                        not skill.enabled
                        or skill.manifest.get("role") != "extension"
                    ):
                        continue
                    if (
                        skill.scenes
                        and scene.contract not in skill.scenes
                        and "*" not in skill.scenes
                        and "system" not in skill.scenes
                    ):
                        continue
                    triggers = [
                        str(item).lower()
                        for item in (skill.manifest.get("triggers") or [])
                    ]
                    if triggers and not any(item in prompt_lower for item in triggers):
                        continue
                    if all(item.name != skill.name for item in selected):
                        selected.append(skill)
            selected_names = [skill.name for skill in selected]
            self._update_task(task_id, skills_used=selected_names)
            emit_event(
                task_id,
                "skills.selected",
                "按任务动态匹配技能：" + ("、".join(selected_names) if selected_names else "无"),
                {"skills": [skill.to_doc() for skill in selected]},
            )

            review_enabled, review_reason, max_rounds = self._review_policy(task, scene)
            preferences = self._load_preferences(task)
            if task.params.get("brand_color"):
                preferences = {**preferences, "brand_color": task.params["brand_color"]}
            if task.params.get("audience"):
                preferences = {**preferences, "audience": task.params["audience"]}
            if task.params.get("tone"):
                preferences = {**preferences, "tone": task.params["tone"]}
            if "brand_color" in preferences:
                preferences = {
                    **preferences,
                    "brand_color": validate_hex_color(preferences.get("brand_color")),
                }

            plan = self._plan(task, scene, selected, knowledge, review_enabled, review_reason, max_rounds)
            Blackboard(task_id).write("plan", plan, "编排器")
            emit_event(task_id, "plan.created", "任务计划已写入共享黑板", plan)

            reasoning_plan = self._reasoning_plan(
                task,
                scene,
                selected,
                knowledge,
                preferences,
                review_enabled,
                review_reason,
                max_rounds,
            )
            if reasoning_plan:
                Blackboard(task_id).write("reasoning_plan", reasoning_plan, "推理规划")
                emit_event(
                    task_id,
                    "reasoning.plan",
                    "推理规划已写入共享黑板",
                    {
                        "task": reasoning_plan.get("task"),
                        "chosen_approach": reasoning_plan.get("chosen_approach"),
                        "risks": reasoning_plan.get("risks"),
                        "verification": reasoning_plan.get("verification"),
                    },
                )

            self._check_cancel(task_id)
            emit_event(
                task_id,
                "agent.started",
                f"{scene.main.name} 开始撰写初稿",
                {"agent": scene.main.name, "tier": scene.main.tier, "stage": "draft"},
            )
            draft = self._draft(
                task,
                scene,
                selected,
                knowledge,
                preferences,
                round_no=0,
                reasoning_plan=reasoning_plan,
            )
            draft = self._normalize_draft(draft, scene, task)
            self._update_task(task_id, title=str(draft.get("title") or task.title)[:255])
            Blackboard(task_id).write("draft_v1", draft, scene.main.name)
            emit_event(
                task_id,
                "draft.ready",
                f"初稿已写入黑板 draft_v1（{draft.get('title', '')}）",
                {"title": draft.get("title"), "format": draft.get("format"), "round": 0},
            )

            if review_enabled:
                for round_no in range(1, max_rounds + 1):
                    self._check_cancel(task_id)
                    reviews = self._run_reviews(task, scene, draft, round_no)
                    if not reviews:
                        emit_event(
                            task_id,
                            "warning",
                            "评审 Agent 未返回可用结果，直接交付当前版本",
                            {"round": round_no},
                        )
                        break
                    scores = [
                        float(item["score"])
                        for item in reviews
                        if item.get("score") is not None
                    ]
                    final_score = round(sum(scores) / len(scores), 2) if scores else None
                    high_issues = any(
                        issue.get("severity") == "high"
                        for item in reviews
                        for issue in (item.get("issues") or [])
                        if isinstance(issue, dict)
                    )
                    passed = (
                        final_score is not None
                        and final_score >= self.settings.review_threshold
                        and not high_issues
                    )
                    emit_event(
                        task_id,
                        "review.summary",
                        (
                            f"第 {round_no} 轮评审均分 {final_score:.1f}，"
                            + ("通过" if passed else "需要修订")
                        )
                        if final_score is not None
                        else f"第 {round_no} 轮评审未给出有效分数",
                        {
                            "round": round_no,
                            "average_score": final_score,
                            "passed": passed,
                            "high_issues": high_issues,
                            "threshold": self.settings.review_threshold,
                        },
                    )
                    if passed:
                        break
                    if round_no >= max_rounds:
                        break
                    self._check_cancel(task_id)
                    emit_event(
                        task_id,
                        "agent.started",
                        f"{scene.main.name} 开始第 {round_no} 轮修订",
                        {"agent": scene.main.name, "tier": scene.main.tier, "stage": "revise", "round": round_no},
                    )
                    try:
                        revised = self._draft(
                            task,
                            scene,
                            selected,
                            knowledge,
                            preferences,
                            round_no=round_no,
                            previous_draft=draft,
                            reviews=reviews,
                            reasoning_plan=reasoning_plan,
                        )
                        draft = self._normalize_draft(revised, scene, task)
                        revision_rounds = round_no
                        Blackboard(task_id).write(
                            f"draft_v{round_no + 1}", draft, scene.main.name
                        )
                        emit_event(
                            task_id,
                            "revision.done",
                            f"第 {round_no} 轮修订完成，写入黑板 draft_v{round_no + 1}",
                            {"round": round_no, "title": draft.get("title")},
                        )
                    except Exception as exc:  # noqa: BLE001 - a failed revision must not lose the draft
                        logger.exception("revision failed for task %s", task_id)
                        emit_event(
                            task_id,
                            "warning",
                            f"第 {round_no} 轮修订失败，保留上一版：{str(exc)[:200]}",
                            {"round": round_no},
                        )
                        break
            else:
                emit_event(
                    task_id,
                    "review.skipped",
                    f"跳过评审：{review_reason}",
                    {"reason": review_reason},
                )

            Blackboard(task_id).write("final", draft, scene.main.name)
            emit_event(
                task_id,
                "final.ready",
                "终稿已确定，准备生成交付物",
                {"title": draft.get("title"), "revision_rounds": revision_rounds},
            )
            self._check_cancel(task_id)
            artifacts = self._deliver(
                task, scene, draft, selected, knowledge, preferences
            )
            self._check_cancel(task_id)
            if not self._finish(
                task_id,
                "succeeded",
                quality_score=final_score,
                revision_rounds=revision_rounds,
                error=None,
            ):
                return
            duration_ms = int((time.perf_counter() - started) * 1000)
            emit_event(
                task_id,
                "task.completed",
                (
                    f"任务完成，产出 {len(artifacts)} 个交付物"
                    + (f"，质量分 {final_score:.1f}" if final_score is not None else "")
                ),
                {
                    "artifacts": [
                        {"id": item.id, "name": item.name, "kind": item.kind, "size": item.size}
                        for item in artifacts
                    ],
                    "quality_score": final_score,
                    "revision_rounds": revision_rounds,
                    "duration_ms": duration_ms,
                },
            )
        except TaskStopped:
            logger.info("task %s stopped: missing or already terminal", task_id)
        except TaskCanceled:
            if self._finish(task_id, "canceled", error="任务被用户取消"):
                emit_event(task_id, "task.canceled", "任务被用户取消")
        except BudgetExceeded as exc:
            if task is not None and scene is not None and draft is not None:
                emit_event(
                    task_id,
                    "warning",
                    "达到 token 预算上限，跳过剩余评审并交付当前版本",
                    {"error": str(exc)},
                )
                try:
                    self._check_cancel(task_id)
                    artifacts = self._deliver(
                        task, scene, draft, selected, knowledge, preferences
                    )
                    self._check_cancel(task_id)
                    if not self._finish(
                        task_id,
                        "succeeded",
                        quality_score=final_score,
                        revision_rounds=revision_rounds,
                        error=None,
                    ):
                        return
                    emit_event(
                        task_id,
                        "task.completed",
                        f"任务完成（预算保护），产出 {len(artifacts)} 个交付物",
                        {
                            "artifacts": [
                                {"id": item.id, "name": item.name, "kind": item.kind, "size": item.size}
                                for item in artifacts
                            ],
                            "quality_score": final_score,
                            "revision_rounds": revision_rounds,
                            "budget_limited": True,
                        },
                    )
                    return
                except TaskCanceled:
                    if self._finish(task_id, "canceled", error="任务被用户取消"):
                        emit_event(task_id, "task.canceled", "任务被用户取消")
                    return
                except TaskStopped:
                    logger.info("task %s stopped while delivering", task_id)
                    return
                except Exception as inner:  # noqa: BLE001
                    logger.exception("delivery after budget exceeded failed")
                    self._fail(task_id, str(inner))
                    return
            self._fail(task_id, str(exc))
        except Exception as exc:  # noqa: BLE001 - always surface a terminal state
            logger.exception("task %s failed", task_id)
            self._fail(task_id, str(exc))

    # ------------------------------------------------------------------ routing
    def _route(self, task: Task) -> RouteDecision:
        filename = task.params.get("filename") if isinstance(task.params, dict) else None
        return self.router.route(
            task.prompt,
            scene=task.scene or "auto",
            task_id=task.id,
            filename=filename,
        )

    def _retrieve(self, task: Task) -> list[dict[str, Any]]:
        try:
            return self.knowledge.retrieve(
                task.prompt,
                top_k=3,
                task_id=task.id,
                owner_id=task.owner_id,
            )
        except BudgetExceeded:
            raise
        except Exception:  # noqa: BLE001 - RAG is an enhancement, not a hard dependency
            logger.exception("knowledge retrieval failed for task %s", task.id)
            emit_event(task.id, "warning", "资料库检索失败，本次不使用外部资料", {})
            return []

    # ------------------------------------------------------------------ drafting
    def _draft(
        self,
        task: Task,
        scene: SceneSpec,
        selected: list[SkillManifest],
        knowledge: list[dict[str, Any]],
        preferences: dict[str, Any],
        round_no: int = 0,
        previous_draft: dict[str, Any] | None = None,
        reviews: list[dict[str, Any]] | None = None,
        reasoning_plan: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        format_hint = task.params.get("format")
        audience = task.params.get("audience") or preferences.get("audience")
        tone = task.params.get("tone") or preferences.get("tone")
        brand_color = task.params.get("brand_color") or preferences.get("brand_color")
        if brand_color:
            brand_color = validate_hex_color(brand_color)
        messages = build_draft_messages(
            scene=scene,
            prompt=task.prompt,
            skill_docs=[skill.to_doc() for skill in selected],
            knowledge=knowledge,
            preferences=preferences,
            format_hint=format_hint,
            audience=audience,
            tone=tone,
            previous_draft=previous_draft,
            reviews=reviews,
            round_no=round_no,
            reasoning_plan=reasoning_plan,
        )
        meta = {
            "stage": "revise" if previous_draft is not None else "draft",
            "scene": scene.id,
            "contract": scene.contract,
            "prompt": task.prompt,
            "round": round_no,
            "format_hint": format_hint,
            "brand_color": brand_color,
            "knowledge": knowledge,
            "audience": audience,
        }
        response = self._call_json(
            messages,
            tier=scene.main.tier,
            agent=scene.main.name,
            task_id=task.id,
            meta=meta,
            temperature=0.4 if previous_draft is not None else 0.7,
        )
        return response

    def _call_json(
        self,
        messages: list[dict[str, str]],
        tier: str,
        agent: str,
        task_id: str,
        meta: dict[str, Any],
        temperature: float | None = None,
    ) -> dict[str, Any]:
        try:
            response: LLMResponse = self.gateway.chat(
                messages,
                tier=tier,
                agent=agent,
                task_id=task_id,
                want_json=True,
                temperature=temperature,
                meta=meta,
            )
        except LLMFormatError as exc:
            repair = repair_messages(messages, exc.content)
            response = self.gateway.chat(
                repair,
                tier=tier,
                agent=agent,
                task_id=task_id,
                want_json=True,
                temperature=0.0,
                meta=meta,
            )
            return self._as_object(response)
        try:
            return self._as_object(response)
        except ValueError:
            repair = repair_messages(messages, response.content)
            response = self.gateway.chat(
                repair,
                tier=tier,
                agent=agent,
                task_id=task_id,
                want_json=True,
                temperature=0.0,
                meta=meta,
            )
            return self._as_object(response)

    @staticmethod
    def _as_object(response: LLMResponse) -> dict[str, Any]:
        if isinstance(response.parsed, dict):
            return response.parsed
        return extract_json_object(response.content)

    # ------------------------------------------------------------------ review loop
    def _review_policy(self, task: Task, scene: SceneSpec) -> tuple[bool, str, int]:
        max_rounds = task.params.get("max_review_rounds")
        if max_rounds is None:
            max_rounds = self.settings.max_review_rounds
        max_rounds = int(max_rounds)
        if task.params.get("fast"):
            return False, "快速模式", max_rounds
        if not task.review_enabled:
            return False, "任务创建时关闭了评审", max_rounds
        if max_rounds <= 0:
            return False, "最大评审轮次为 0", max_rounds
        threshold = scene.skip_review_below_chars
        if threshold is not None and len(task.prompt) < threshold:
            return False, f"任务较短（<{threshold} 字）", max_rounds
        return True, "", max_rounds

    def _run_reviews(
        self,
        task: Task,
        scene: SceneSpec,
        draft: dict[str, Any],
        round_no: int,
    ) -> list[dict[str, Any]]:
        reviewers = list(scene.reviewers)
        if not reviewers:
            return []

        def review_one(reviewer) -> dict[str, Any]:
            messages = build_review_messages(
                scene, reviewer, task.prompt, draft, round_no=round_no
            )
            payload = self._call_json(
                messages,
                tier=reviewer.tier,
                agent=reviewer.name,
                task_id=task.id,
                meta={
                    "stage": "review",
                    "scene": scene.id,
                    "contract": scene.contract,
                    "role": reviewer.role,
                    "round": round_no,
                    "prompt": task.prompt,
                },
                temperature=0.2,
            )
            return self._normalize_review(payload, reviewer)

        results: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=max(1, len(reviewers))) as executor:
            futures = {
                executor.submit(review_one, reviewer): reviewer
                for reviewer in reviewers
            }
            for future in as_completed(futures):
                reviewer = futures[future]
                try:
                    review = future.result()
                except BudgetExceeded:
                    raise
                except Exception as exc:  # noqa: BLE001 - one reviewer may fail
                    logger.exception("reviewer %s failed", reviewer.name)
                    emit_event(
                        task.id,
                        "warning",
                        f"评审「{reviewer.name}」未返回结果：{str(exc)[:200]}",
                        {"reviewer": reviewer.name, "round": round_no},
                    )
                    continue
                results[reviewer.name] = review
                self._save_review(task.id, round_no, review)
                Blackboard(task.id).write(
                    f"review_{round_no}_{reviewer.role}", review, reviewer.name
                )
                score = review.get("score")
                score_text = f"{score:.1f} 分" if isinstance(score, (int, float)) else "无评分"
                verdict_text = "通过" if review.get("verdict") == "pass" else "需修订"
                emit_event(
                    task.id,
                    "review.ready",
                    f"{reviewer.name}：{score_text}（{verdict_text}）",
                    {"review": review, "round": round_no},
                )
        return [results[reviewer.name] for reviewer in reviewers if reviewer.name in results]

    @staticmethod
    def _normalize_review(payload: dict[str, Any], reviewer) -> dict[str, Any]:
        try:
            score = float(payload.get("score"))
        except (TypeError, ValueError):
            score = None
        if score is not None:
            score = round(max(0.0, min(10.0, score)), 1)
        issues: list[dict[str, Any]] = []
        for item in payload.get("issues") or []:
            if not isinstance(item, dict):
                continue
            severity = str(item.get("severity") or "medium").lower()
            if severity not in {"high", "medium", "low"}:
                severity = "medium"
            issues.append(
                {
                    "severity": severity,
                    "problem": str(item.get("problem") or "")[:500],
                    "fix": str(item.get("fix") or "")[:500],
                }
            )
        suggestions = [str(item)[:500] for item in (payload.get("suggestions") or [])]
        verdict = str(payload.get("verdict") or "")
        if verdict not in {"pass", "revise"}:
            verdict = "pass" if (score is not None and score >= 8.0) else "revise"
        return {
            "reviewer": reviewer.name,
            "role": reviewer.role,
            "score": score,
            "verdict": verdict,
            "issues": issues,
            "suggestions": suggestions,
        }

    def _save_review(self, task_id: str, round_no: int, review: dict[str, Any]) -> None:
        with SessionLocal() as db:
            db.add(
                Review(
                    task_id=task_id,
                    round=round_no,
                    reviewer=review["reviewer"],
                    role=review["role"],
                    score=review["score"],
                    verdict=review["verdict"],
                    issues=review["issues"],
                    suggestions=review["suggestions"],
                )
            )
            db.commit()

    # ------------------------------------------------------------------ delivery
    def _skill_for(self, scene: str, draft: dict[str, Any], selected: list[SkillManifest]) -> str:
        preferred = ""
        if scene == "office":
            mapping = {
                "pptx": "pptx_generator",
                "docx": "docx_generator",
                "xlsx": "xlsx_generator",
                "html": "guizang_ppt",
            }
            preferred = mapping.get(str(draft.get("format") or "docx"), "docx_generator")
        elif scene == "aigc":
            preferred = "storyboard_exporter"
        elif scene == "coding":
            preferred = "code_project"
        else:
            preferred = "markdown_exporter"

        candidates: list[str] = []
        if preferred and self.registry.get(preferred) is not None:
            candidates.append(preferred)
        for skill in selected:
            if skill.enabled and skill.name not in candidates:
                candidates.append(skill.name)
        for skill in self.registry.list():
            if (
                skill.enabled
                and (not skill.scenes or scene in skill.scenes or "system" in skill.scenes)
                and skill.name not in candidates
            ):
                candidates.append(skill.name)
        for name in candidates:
            manifest = self.registry.get(name)
            if manifest is not None and manifest.enabled:
                return name
        raise SkillError("当前场景没有可用的交付技能，请至少启用一个匹配技能。")

    def _deliver(
        self,
        task: Task,
        scene: SceneSpec,
        draft: dict[str, Any],
        selected: list[SkillManifest],
        knowledge: list[dict[str, Any]],
        preferences: dict[str, Any],
    ) -> list[Artifact]:
        workspace = self._workspace(task.id)
        outputs = workspace / "outputs"
        outputs.mkdir(parents=True, exist_ok=True)
        primary = self._skill_for(scene.contract, draft, selected)
        # User skills are additive: the scene's primary built-in still produces
        # the core deliverable, while selected user skills can add artifacts.
        extensions = [
            skill.name
            for skill in selected
            if skill.enabled
            and skill.name != primary
            and (
                skill.source == "user"
                or skill.manifest.get("role") == "extension"
            )
        ]
        context = SkillContext(
            task_id=task.id,
            workspace=workspace,
            outputs=outputs,
            settings=self.settings,
            preferences=preferences,
            sources=knowledge,
            prompt=task.prompt,
        )
        records: list[Artifact] = []
        executed: list[str] = []
        plans = [(primary, True), *((name, False) for name in extensions)]
        for skill_name, required in plans:
            self._check_cancel(task.id)
            emit_event(
                task.id,
                "skill.started",
                f"执行技能 {skill_name}",
                {
                    "skill": skill_name,
                    "title": draft.get("title"),
                    "required": required,
                },
            )
            try:
                specs = self.registry.execute(skill_name, draft, context)
            except Exception as exc:
                if required:
                    raise SkillError(f"技能 {skill_name} 执行失败：{exc}") from exc
                emit_event(
                    task.id,
                    "warning",
                    f"扩展技能 {skill_name} 执行失败，已跳过：{str(exc)[:200]}",
                    {"skill": skill_name},
                )
                continue
            if not specs:
                if required:
                    raise SkillError(f"技能 {skill_name} 没有产出文件")
                emit_event(
                    task.id,
                    "warning",
                    f"扩展技能 {skill_name} 没有产出文件，已跳过",
                    {"skill": skill_name},
                )
                continue
            skill_records: list[Artifact] = []
            with SessionLocal() as db:
                for spec in specs:
                    raw_path = Path(spec["path"])
                    path = ensure_within(
                        raw_path if raw_path.is_absolute() else outputs / raw_path,
                        outputs,
                    )
                    if not path.exists():
                        raise SkillError(f"技能声明的产物不存在：{path.name}")
                    relative = path.relative_to(self.settings.data_dir).as_posix()
                    record = Artifact(
                        task_id=task.id,
                        name=str(spec.get("name") or path.name),
                        kind=str(spec.get("kind") or "file"),
                        mime=str(spec.get("mime") or "application/octet-stream"),
                        size=path.stat().st_size,
                        path=relative,
                        preview=str(spec.get("preview") or "")[:4000],
                    )
                    db.add(record)
                    db.flush()
                    skill_records.append(record)
                db.commit()
                for record in skill_records:
                    db.refresh(record)
            records.extend(skill_records)
            executed.append(skill_name)
            for record in skill_records:
                emit_event(
                    task.id,
                    "artifact.created",
                    f"产物已生成：{record.name}",
                    {
                        "artifact_id": record.id,
                        "name": record.name,
                        "kind": record.kind,
                        "size": record.size,
                        "download_url": f"/api/tasks/{task.id}/artifacts/{record.id}/download",
                    },
                )
            emit_event(
                task.id,
                "skill.finished",
                f"技能 {skill_name} 完成，产出 {len(skill_records)} 个文件",
                {"skill": skill_name, "count": len(skill_records)},
            )
        if not records:
            raise SkillError("任务没有生成任何可交付文件")
        current = self._get_task(task.id)
        existing = list(current.skills_used or []) if current else []
        merged = list(dict.fromkeys([*existing, *executed]))
        self._update_task(task.id, skills_used=merged)
        return records

    # ------------------------------------------------------------------ normalization
    def _normalize_draft(
        self, draft: dict[str, Any], scene: SceneSpec, task: Task
    ) -> dict[str, Any]:
        if not isinstance(draft, dict):
            draft = {}
        result = dict(draft)
        title = str(result.get("title") or task.title or "未命名交付物").strip()[:120]
        result["title"] = title or "未命名交付物"

        if scene.contract == "office":
            hint = task.params.get("format")
            fmt = str(result.get("format") or "").lower()
            if fmt not in {"pptx", "docx", "xlsx", "html"}:
                fmt = self._detect_office_format(task.prompt, hint)
            if hint in {"pptx", "docx", "xlsx", "html"}:
                fmt = hint
            result["format"] = fmt
            result["subtitle"] = str(result.get("subtitle") or "")
            result["summary"] = str(result.get("summary") or "")
            result["sections"] = normalize_sections(result)
            if not result["sections"]:
                result["sections"] = [
                    {
                        "heading": "内容",
                        "paragraphs": [task.prompt[:600]],
                        "bullets": [],
                        "table": None,
                    }
                ]
            result["brand_color"] = validate_hex_color(
                result.get("brand_color") or task.params.get("brand_color")
            )
        elif scene.contract == "aigc":
            result["logline"] = str(result.get("logline") or "")
            result["theme"] = str(result.get("theme") or "")
            result["characters"] = [
                item for item in (result.get("characters") or []) if isinstance(item, dict)
            ]
            scenes: list[dict[str, Any]] = []
            for item in result.get("scenes") or []:
                if not isinstance(item, dict):
                    continue
                item = dict(item)
                item["shots"] = [
                    shot for shot in (item.get("shots") or []) if isinstance(shot, dict)
                ]
                scenes.append(item)
            if not scenes:
                scenes = [
                    {
                        "scene_no": 1,
                        "location": "待定场景",
                        "time": "待定",
                        "summary": task.prompt[:120],
                        "shots": [
                            {
                                "shot_no": "1-1",
                                "duration": "4s",
                                "visual": task.prompt[:160],
                                "dialogue": "",
                                "camera": "中景",
                            }
                        ],
                    }
                ]
            result["scenes"] = scenes
            result["prompts"] = [str(item) for item in (result.get("prompts") or [])]
            result["production_notes"] = [
                str(item) for item in (result.get("production_notes") or [])
            ]
        elif scene.contract == "coding":
            result["summary"] = str(result.get("summary") or "")
            result["stack"] = [str(item) for item in (result.get("stack") or [])]
            result["plan"] = [str(item) for item in (result.get("plan") or [])]
            result["tests"] = [str(item) for item in (result.get("tests") or [])]
            result["run_command"] = str(result.get("run_command") or "")
            files = [
                item
                for item in (result.get("files") or [])
                if isinstance(item, dict) and item.get("path")
            ]
            if not files:
                files = [
                    {
                        "path": "README.md",
                        "language": "markdown",
                        "content": result["summary"] or task.prompt,
                    }
                ]
            result["files"] = files
        else:
            result["summary"] = str(result.get("summary") or "")
            result["sections"] = normalize_sections(result)
            if not result["sections"]:
                result["sections"] = [
                    {
                        "heading": "回答",
                        "paragraphs": [task.prompt[:800]],
                        "bullets": [],
                        "table": None,
                    }
                ]
        return result

    @staticmethod
    def _detect_office_format(prompt: str, hint: str | None) -> str:
        if hint in {"pptx", "docx", "xlsx", "html"}:
            return hint
        low = prompt.lower()
        if (
            "html" in low
            or "网页ppt" in low
            or "网页 ppt" in low
            or "网页幻灯片" in prompt
            or "guizang" in low
            or "归藏" in prompt
        ):
            return "html"
        if "ppt" in low or "演示" in prompt or "幻灯片" in prompt or "路演" in prompt:
            return "pptx"
        if "excel" in low or "表格" in prompt or "xlsx" in low or "数据表" in prompt:
            return "xlsx"
        return "docx"

    # ------------------------------------------------------------------ helpers
    def _reasoning_plan(
        self,
        task: Task,
        scene: SceneSpec,
        selected: list[SkillManifest],
        knowledge: list[dict[str, Any]],
        preferences: dict[str, Any],
        review_enabled: bool,
        review_reason: str,
        max_rounds: int,
    ) -> dict[str, Any] | None:
        if not self.settings.reasoning_planner_enabled or task.params.get("fast"):
            return None
        planners = [
            skill for skill in selected if skill.manifest.get("role") == "planner"
        ]
        if not planners:
            return None
        instructions = "\n\n".join(
            skill.instructions for skill in planners if skill.instructions
        )
        if not instructions:
            return None
        format_hint = task.params.get("format")
        audience = task.params.get("audience") or preferences.get("audience")
        tone = task.params.get("tone") or preferences.get("tone")
        messages = build_plan_messages(
            scene=scene,
            prompt=task.prompt,
            planner_instructions=instructions,
            knowledge=knowledge,
            preferences=preferences,
            format_hint=format_hint,
            audience=audience,
            tone=tone,
            review_enabled=review_enabled,
            review_reason=review_reason,
            max_rounds=max_rounds,
        )
        try:
            return self._call_json(
                messages,
                tier=scene.main.tier,
                agent="推理规划",
                task_id=task.id,
                meta={
                    "stage": "plan",
                    "scene": scene.id,
                    "contract": scene.contract,
                    "prompt": task.prompt,
                    "format_hint": format_hint,
                    "knowledge": knowledge,
                    "audience": audience,
                },
                temperature=0.3,
            )
        except BudgetExceeded:
            raise
        except Exception as exc:  # noqa: BLE001 - planning is advisory
            logger.exception("reasoning planner failed")
            emit_event(
                task.id,
                "warning",
                f"推理规划未返回结果，按原流程继续：{str(exc)[:200]}",
                {"stage": "plan"},
            )
            return None

    def _plan(
        self,
        task: Task,
        scene: SceneSpec,
        selected: list[SkillManifest],
        knowledge: list[dict[str, Any]],
        review_enabled: bool,
        review_reason: str,
        max_rounds: int,
    ) -> dict[str, Any]:
        steps = [
            "检索资料库并裁剪上下文",
            f"{scene.main.name}（{scene.main.tier.upper()}）产出初稿",
        ]
        if review_enabled:
            steps.append(
                f"{len(scene.reviewers)} 位 AUX 评审独立打分，阈值 {self.settings.review_threshold}"
            )
            steps.append(f"主笔按评审意见修订，最多 {max_rounds} 轮")
        else:
            steps.append(f"跳过评审：{review_reason}")
        steps.append("执行技能并落盘交付物")
        return {
            "goal": task.prompt[:600],
            "scene": scene.id,
            "scene_label": scene.label,
            "skills": [skill.name for skill in selected],
            "review_enabled": review_enabled,
            "max_review_rounds": max_rounds,
            "knowledge_count": len(knowledge),
            "steps": steps,
        }

    def _load_preferences(self, task: Task) -> dict[str, Any]:
        scope = f"user:{task.owner_id}" if task.owner_id else "user"
        try:
            with SessionLocal() as db:
                rows = db.scalars(select(Memory).where(Memory.scope == scope)).all()
                return {row.key: row.value for row in rows}
        except Exception:  # noqa: BLE001
            logger.exception("failed to load preferences")
            return {}

    def _workspace(self, task_id: str) -> Path:
        return self.settings.artifacts_dir / task_id

    def _get_task(self, task_id: str) -> Task | None:
        with SessionLocal() as db:
            return db.get(Task, task_id)

    def _claim_task(self, task_id: str) -> Task | None:
        """Atomically move queued -> running.  Only one worker can win."""
        with SessionLocal() as db:
            result = db.execute(
                update(Task)
                .where(
                    Task.id == task_id,
                    Task.status == "queued",
                    Task.cancel_requested.is_(False),
                )
                .values(status="running", started_at=utcnow_iso(), error=None)
            )
            db.commit()
            if result.rowcount == 0:
                return None
            return db.get(Task, task_id)

    def _update_task(self, task_id: str, **fields: Any) -> None:
        with SessionLocal() as db:
            task = db.get(Task, task_id)
            if task is None:
                return
            for key, value in fields.items():
                setattr(task, key, value)
            db.commit()

    def _check_cancel(self, task_id: str) -> None:
        with SessionLocal() as db:
            task = db.get(Task, task_id)
            if task is None:
                raise TaskStopped()
            if task.cancel_requested or task.status == "canceled":
                raise TaskCanceled()
            if task.status in TERMINAL:
                raise TaskStopped()

    def _finish(self, task_id: str, status: str, **fields: Any) -> bool:
        with SessionLocal() as db:
            task = db.get(Task, task_id)
            if task is None:
                return False
            if task.status in TERMINAL and task.status != status:
                # Another owner already closed this task; never overwrite it.
                return False
            totals = db.execute(
                select(
                    func.coalesce(func.sum(UsageRecord.total_tokens), 0),
                    func.coalesce(func.sum(UsageRecord.cost), 0.0),
                ).where(UsageRecord.task_id == task_id)
            ).one()
            task.status = status
            task.total_tokens = int(totals[0] or 0)
            task.total_cost = round(float(totals[1] or 0.0), 6)
            task.finished_at = utcnow_iso()
            for key, value in fields.items():
                setattr(task, key, value)
            db.commit()
            return True

    def _fail(self, task_id: str, message: str) -> None:
        if self._finish(task_id, "failed", error=(message or "未知错误")[:2000]):
            emit_event(task_id, "task.failed", f"任务失败：{(message or '未知错误')[:300]}")
