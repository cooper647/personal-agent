---
name: storyboard_exporter
description: 当需要输出短剧剧本、分镜表、镜头清单、角色设定或画面提示词时使用本技能。输入 AIGC 初稿 JSON（characters/scenes/shots/prompts），输出分镜 Markdown 与 Word 文档。
scenes: [aigc]
version: 1.0.0
input: aigc draft JSON
output: outputs/<剧名>_分镜.md, outputs/<剧名>_分镜.docx
---

## 使用步骤

1. 读取 `title`、`logline`、`theme`、`characters`、`scenes`、`prompts`、`production_notes`。
2. 生成 Markdown：故事梗概、角色表、逐场分镜表（镜头号/时长/画面/台词/运镜）、提示词与制作备注。
3. 复用 Word 构建器生成一份可交付的分镜文档。
4. 输出两个产物，并返回路径与结构预览。

## 约束

- 分镜表使用真实表格，镜头号与场次保持一致。
- 文件名会做安全清洗；不覆盖已有文件。
