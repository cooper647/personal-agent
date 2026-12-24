"""Generate teacher reasoning-plan traces for distillation / SFT data prep.

The teacher is the configured MAIN model.  It follows the scene planner plus
the public reasoning-planning skill and returns a structured, auditable plan
(not private chain-of-thought).  The output is JSONL with chat-style messages.

Usage:
    python scripts/build_distillation_data.py --limit 8 \
        --out eval/distillation/teacher-plans.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.core.agents import get_agent_config
from app.core.jsonutil import extract_json_object
from app.core.prompts import build_plan_messages
from app.database import init_db
from app.services.runtime import get_gateway, get_registry


def _format_hint(expected_kind: str | None) -> str | None:
    return {
        "presentation": "pptx",
        "document": "docx",
        "spreadsheet": "xlsx",
    }.get(str(expected_kind or "").lower())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(ROOT / "eval" / "dataset.json"))
    parser.add_argument("--out", default=str(ROOT / "eval" / "distillation" / "teacher-plans.jsonl"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--scene", default="")
    parser.add_argument("--tier", default="main")
    args = parser.parse_args()

    dataset = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    if args.scene:
        dataset = [item for item in dataset if item.get("scene") == args.scene]
    if args.limit > 0:
        dataset = dataset[: args.limit]

    settings = get_settings()
    init_db()
    agent_config = get_agent_config()
    registry = get_registry()
    gateway = get_gateway()
    teacher_model = settings.tiers[args.tier].model
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with out_path.open("w", encoding="utf-8") as handle:
        for item in dataset:
            scene_id = str(item.get("scene") or "general")
            scene = agent_config.get(scene_id)
            if scene.id != scene_id:
                scene = agent_config.get("general")
            planner_names = [
                f"{scene.contract}_planner",
                "signature_planner",
                "reasoning_planner",
            ]
            instructions = "\n\n".join(
                manifest.instructions
                for name in planner_names
                if (manifest := registry.get(name)) is not None
            )
            prompt = str(item.get("prompt") or "").strip()
            if not prompt:
                continue
            messages = build_plan_messages(
                scene=scene,
                prompt=prompt,
                planner_instructions=instructions,
                knowledge=[],
                preferences={},
                format_hint=_format_hint(item.get("expected_kind")),
                audience=None,
                tone=None,
                review_enabled=True,
                max_rounds=settings.max_review_rounds,
            )
            try:
                response = gateway.chat(
                    messages,
                    tier=args.tier,
                    agent="teacher-plan",
                    want_json=True,
                    temperature=0.3,
                    meta={
                        "stage": "plan",
                        "scene": scene.id,
                        "contract": scene.contract,
                        "prompt": prompt,
                        "format_hint": _format_hint(item.get("expected_kind")),
                        "knowledge": [],
                    },
                )
                plan = extract_json_object(response.content)
            except Exception as exc:  # noqa: BLE001 - one bad sample should not kill the batch
                print(f"skip {item.get('id')}: {str(exc)[:200]}")
                continue
            record = {
                "id": item.get("id"),
                "scene": scene.id,
                "prompt": prompt,
                "teacher_model": teacher_model,
                "teacher_mode": "demo" if settings.demo_mode else "real",
                "plan": plan,
                "messages": [
                    *messages,
                    {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)},
                ],
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    print(f"exported {count} teacher-plan records to {out_path}")


if __name__ == "__main__":
    main()
