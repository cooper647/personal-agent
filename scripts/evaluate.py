"""Run the small evaluation set against a running Agent platform.

Usage:
    python scripts/evaluate.py --base-url http://127.0.0.1:8010
    python scripts/evaluate.py --token agent_xxx --limit 4
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.evaluation import score_task, summarize


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8010")
    parser.add_argument("--token", default="")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--dataset", default=str(ROOT / "eval" / "dataset.json"))
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {args.token}"} if args.token else {}

    health = requests.get(f"{base}/api/health", timeout=10)
    health.raise_for_status()
    print("server:", health.json())

    dataset = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    if args.limit:
        dataset = dataset[: args.limit]

    results: list[dict] = []
    for item in dataset:
        started = time.perf_counter()
        response = requests.post(
            f"{base}/api/tasks",
            json={
                "prompt": item["prompt"],
                "scene": item["scene"],
                "params": {"review": True},
            },
            headers=headers,
            timeout=30,
        )
        if response.status_code != 201:
            print(f"{item['id']}: create failed {response.status_code} {response.text[:200]}")
            results.append(
                {
                    "id": item["id"],
                    "scene": item["scene"],
                    "prompt": item["prompt"],
                    "status": "create_failed",
                    "success": False,
                    "artifact_ok": False,
                    "artifact_count": 0,
                    "quality_score": None,
                    "revision_rounds": 0,
                    "tokens": 0,
                    "cost": 0.0,
                    "keyword_hits": [],
                    "keyword_total": len(item.get("expected_keywords", [])),
                    "keyword_rate": 0.0,
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                }
            )
            continue
        task = response.json()
        task_id = task["id"]
        deadline = time.time() + args.timeout
        detail = None
        while time.time() < deadline:
            detail = requests.get(
                f"{base}/api/tasks/{task_id}", headers=headers, timeout=10
            ).json()
            if detail.get("status") in {"succeeded", "failed", "canceled"}:
                break
            time.sleep(1.0)
        if detail is None:
            detail = {"status": "timeout", "artifacts": [], "final_draft": None}
        score = score_task(
            detail,
            item.get("expected_keywords", []),
            item.get("expected_kind", ""),
        )
        score.update(
            {
                "id": item["id"],
                "task_id": task_id,
                "scene": item["scene"],
                "prompt": item["prompt"],
                "title": detail.get("title"),
                "duration_ms": int((time.perf_counter() - started) * 1000),
            }
        )
        results.append(score)
        print(
            f"{item['id']}: {score['status']} | artifacts={score['artifact_count']} "
            f"| quality={score['quality_score']} | tokens={score['tokens']} "
            f"| keywords={score['keyword_rate']}"
        )

    summary = summarize(results)
    by_scene: dict[str, dict] = {}
    for scene in sorted({item["scene"] for item in results}):
        by_scene[scene] = summarize([item for item in results if item["scene"] == scene])

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{timestamp}.json"
    out_path.write_text(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "base_url": base,
                "summary": summary,
                "by_scene": by_scene,
                "results": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("summary:", json.dumps(summary, ensure_ascii=False))
    print("by_scene:", json.dumps(by_scene, ensure_ascii=False))
    print("wrote", out_path)


if __name__ == "__main__":
    main()
