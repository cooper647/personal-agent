"""Export completed tasks as JSONL for evaluation / distillation data prep.

This is raw data, not a ready-to-train SFT file: it contains the task, final
draft, review history and user feedback.  A later pipeline can filter, format
and de-duplicate it.

Usage:
    python scripts/export_training_data.py --out eval/training-data.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.blackboard import Blackboard
from app.database import SessionLocal
from app.models import Review, Task, TaskFeedback


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "eval" / "training-data.jsonl"))
    parser.add_argument("--min-quality", type=float, default=0.0)
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with SessionLocal() as db:
        tasks = list(
            db.scalars(
                select(Task)
                .where(Task.status == "succeeded")
                .order_by(Task.created_at)
            ).all()
        )
        for task in tasks:
            if (
                task.quality_score is not None
                and task.quality_score < args.min_quality
            ):
                continue
            final = Blackboard(task.id).read_latest("final")
            if final is None:
                continue
            reasoning_plan = Blackboard(task.id).read_latest("reasoning_plan")
            plan = Blackboard(task.id).read_latest("plan")
            reviews = [
                {
                    "round": review.round,
                    "reviewer": review.reviewer,
                    "role": review.role,
                    "score": review.score,
                    "verdict": review.verdict,
                    "issues": review.issues,
                    "suggestions": review.suggestions,
                }
                for review in db.scalars(
                    select(Review)
                    .where(Review.task_id == task.id)
                    .order_by(Review.round, Review.id)
                ).all()
            ]
            feedback = [
                {
                    "rating": item.rating,
                    "adopted": item.adopted,
                    "comment": item.comment,
                }
                for item in db.scalars(
                    select(TaskFeedback)
                    .where(TaskFeedback.task_id == task.id)
                    .order_by(TaskFeedback.id)
                ).all()
            ]
            record = {
                "task_id": task.id,
                "scene": task.resolved_scene or task.scene,
                "prompt": task.prompt,
                "final": final,
                "reasoning_plan": reasoning_plan,
                "plan": plan,
                "reviews": reviews,
                "feedback": feedback,
                "quality_score": task.quality_score,
                "revision_rounds": task.revision_rounds,
                "total_tokens": task.total_tokens,
                "total_cost": task.total_cost,
                "created_at": task.created_at,
            }
            with out_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
    print(f"exported {count} records to {out_path}")


if __name__ == "__main__":
    main()
