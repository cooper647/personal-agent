---
name: markdown_exporter
description: 当需要输出通用分析、问答、方案草稿或整理结果时使用本技能。输入通用初稿 JSON（title/summary/sections），输出结构清晰的 Markdown 文档。
scenes: [general]
version: 1.0.0
input: general draft JSON
output: outputs/<标题>.md
---

## 使用步骤

1. 读取 `title`、`summary`、`sections`。
2. 输出 Markdown：标题、一句话结论、小节、段落与要点。
3. 输出 `outputs/<标题>.md`，并返回产物路径与结构预览。

## 约束

- 保留原文中的引用编号；文件名会做安全清洗；不覆盖已有文件。
