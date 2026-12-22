"""Seed the local demo with a knowledge document and one task per scene.

Usage:
    python scripts/seed_demo.py --base-url http://127.0.0.1:8010
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent

TASKS = [
    (
        "ppt",
        "为新能源汽车出海项目制作一份 10 页 PPT，面向海外经销商，突出市场机会、本地化策略与 90 天落地路线图。",
        "auto",
    ),
    (
        "docx",
        "撰写一份 2026 年 Q4 客户成功团队周报，包含本周进展、关键数据、风险与下周计划。",
        "auto",
    ),
    (
        "aigc",
        "创作一部 3 分钟都市悬疑短剧的前三场分镜，主角是深夜便利店店员，主题是‘被遗忘的顾客’。",
        "auto",
    ),
    (
        "coding",
        "用 Python 写一个带 /health 和 /tasks 接口的 FastAPI 服务，包含基础测试和 README。",
        "auto",
    ),
    (
        "general",
        "比较三种个人知识管理工具的适用场景，并给出一个两周内可执行的选型验证方案。",
        "auto",
    ),
    (
        "marketing",
        "为新品发布制作一份 6 页 PPT，面向核心渠道商。",
        "marketing",
    ),
]

MARKETING_SCENE = {
    "id": "marketing",
    "label": "营销场景",
    "tagline": "活动 · 文案 · 增长",
    "description": "为市场活动、品牌文案与增长方案提供专家团队。",
    "examples": ["为新品发布写一份营销方案"],
    "main_name": "营销主笔",
    "main_persona": "你是资深营销策划，擅长活动设计、品牌叙事与增长转化。",
    "main_tier": "main",
    "reviewers": [
        {
            "name": "策略评审",
            "role": "strategy",
            "tier": "aux",
            "focus": "检查目标、洞察与策略逻辑。",
        },
        {
            "name": "执行评审",
            "role": "execution",
            "tier": "aux",
            "focus": "检查预算、排期与落地可行性。",
        },
    ],
    "skills": ["docx_generator", "pptx_generator"],
    "contract": "office",
}


def ensure_custom_scene(base: str, headers: dict[str, str]) -> None:
    scenes = requests.get(f"{base}/api/scenes", headers=headers, timeout=10).json()
    if any(scene["id"] == "marketing" for scene in scenes):
        print("custom scene already present")
        return
    response = requests.post(
        f"{base}/api/scenes", json=MARKETING_SCENE, headers=headers, timeout=30
    )
    response.raise_for_status()
    print("custom scene created: marketing")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8010")
    parser.add_argument("--token", default="")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {args.token}"} if args.token else {}

    health = requests.get(f"{base}/api/health", timeout=10)
    health.raise_for_status()
    print("server:", health.json())

    docs = requests.get(f"{base}/api/knowledge", headers=headers, timeout=10).json()
    sample = ROOT / "examples" / "2026_新能源汽车出海市场简报.md"
    title = sample.stem
    if not any(doc["title"] == title for doc in docs):
        with sample.open("rb") as handle:
            response = requests.post(
                f"{base}/api/knowledge/upload",
                files={"file": (sample.name, handle, "text/markdown")},
                data={"title": title},
                headers=headers,
                timeout=60,
            )
        response.raise_for_status()
        print("knowledge uploaded:", response.json()["chunk_count"], "chunks")
    else:
        print("knowledge already present")

    ensure_custom_scene(base, headers)

    seed: dict[str, str] = {}
    for key, prompt, scene in TASKS:
        response = requests.post(
            f"{base}/api/tasks",
            json={"prompt": prompt, "scene": scene, "params": {"review": True}},
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()
        task = response.json()
        seed[key] = task["id"]
        print(f"created {key}: {task['id']} ({task['title']})")

    deadline = time.time() + args.timeout
    pending = dict(seed)
    while pending and time.time() < deadline:
        for key, task_id in list(pending.items()):
            task = requests.get(
                f"{base}/api/tasks/{task_id}", headers=headers, timeout=10
            ).json()
            if task["status"] in {"succeeded", "failed", "canceled"}:
                print(
                    f"finished {key}: {task['status']} scene={task.get('resolved_scene')} "
                    f"score={task.get('quality_score')} artifacts={len(task.get('artifacts', []))}"
                )
                pending.pop(key)
        if pending:
            time.sleep(1.0)

    out = ROOT / "data" / "seed.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(seed, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out)
    if pending:
        print("still running:", pending)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
