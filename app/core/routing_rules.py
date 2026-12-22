"""Cheap, deterministic routing rules.

Rule matching runs before any model call.  It is the first of the three
routing strategies described in the plan (auto / manual / rule-first).
"""
from __future__ import annotations

import re

SCENE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "coding": (
        "代码", "编程", "python", "javascript", "typescript", "fastapi", "react",
        "vue", "接口", "函数", "bug", "报错", "单元测试", "测试用例", "算法",
        "数据库", "sql", "git", "重构", "脚本", "后端", "前端", "爬虫", "部署",
        "docker", "api", "命令行", "正则",
    ),
    "aigc": (
        "短剧", "剧本", "分镜", "镜头", "台词", "故事板", "角色设定", "人物设定",
        "ai绘画", "提示词", "视频脚本", "动画", "影视", "拍摄", "剧情", "场景设计",
        "运镜", "旁白", "预告片",
    ),
    "office": (
        "ppt", "演示文稿", "幻灯片", "报告", "文档", "word", "excel", "表格",
        "汇报", "周报", "日报", "月报", "季度总结", "年度总结", "总结",
        "大纲", "公文", "会议纪要", "计划书", "述职", "路演", "商业计划", "简报",
    ),
}

_EXT_SCENE = {
    ".py": "coding", ".js": "coding", ".ts": "coding", ".java": "coding",
    ".go": "coding", ".rs": "coding", ".sql": "coding", ".sh": "coding",
    ".docx": "office", ".doc": "office", ".pptx": "office", ".ppt": "office",
    ".xlsx": "office", ".xls": "office", ".pdf": "office", ".csv": "office",
}


def heuristic_route(prompt: str) -> tuple[str, float, str]:
    text = (prompt or "").lower()
    # Explicit file extensions are the strongest signal.
    for ext, scene in _EXT_SCENE.items():
        if ext in text:
            return scene, 0.9, f"检测到文件后缀 {ext}"

    scores: dict[str, int] = {}
    hits: dict[str, list[str]] = {}
    for scene, words in SCENE_KEYWORDS.items():
        matched = [w for w in words if w in text]
        if matched:
            scores[scene] = len(matched)
            hits[scene] = matched

    if not scores:
        return "general", 0.45, "未命中关键词规则"

    scene = max(scores, key=scores.get)
    count = scores[scene]
    confidence = min(0.95, 0.55 + 0.08 * count)
    matched = "、".join(hits[scene][:4])
    return scene, round(confidence, 2), f"命中关键词：{matched}"


def looks_like_report(text: str) -> bool:
    return bool(re.search(r"报告|汇报|周报|日报|月报|总结", text or ""))
