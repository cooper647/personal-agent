---
name: pptx_generator
description: 当用户需要生成可下载的 PPT / 演示文稿 / 幻灯片（.pptx）时使用本技能，例如汇报、路演、方案演示。输入办公初稿 JSON（title/subtitle/sections），输出排版完整的 16:9 PowerPoint 文件。
scenes: [office]
version: 1.0.0
input: office draft JSON
output: outputs/<标题>.pptx
---

## 使用步骤

1. 读取初稿中的 `title`、`subtitle`、`sections`。
2. 封面使用标题、副标题与场景标签；每个 `section` 生成一页，`bullets` 作为要点，`table` 渲染为表格。
3. 统一使用纸色背景、墨色文字与朱红强调色，标题使用衬线中文字体。
4. 在演讲者备注中写入该页的讲述提示，最后加一页“谢谢 / 下一步”。
5. 输出 `outputs/<标题>.pptx`，并返回产物路径与结构预览。

## 约束

- 每个 section 的要点不超过 6 条；超出时由技能自动拆页。
- 文件名会做安全清洗；不覆盖已有文件。
