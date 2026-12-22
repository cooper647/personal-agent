---
name: docx_generator
description: 当需要生成可下载的 Word 文档（.docx）时使用本技能，例如报告、方案、周报、公文、会议纪要。输入办公初稿 JSON（title/subtitle/summary/sections），输出含封面、章节与表格的 Word 文件。
scenes: [office]
version: 1.0.0
input: office draft JSON
output: outputs/<标题>.docx
---

## 使用步骤

1. 读取初稿中的 `title`、`subtitle`、`summary`、`sections`。
2. 生成封面页（标题、副标题、日期、来源），随后分页。
3. 每个 `section` 生成一级标题，`paragraphs` 生成正文段落，`bullets` 生成项目符号列表，`table` 生成带表头的表格。
4. 设置中文字体、1.5 倍行距、页边距与页脚页码。
5. 输出 `outputs/<标题>.docx`，并返回产物路径与结构预览。

## 约束

- 使用真实 Word 样式（标题、列表、表格），不要用空格模拟版式。
- 文件名会做安全清洗；不覆盖已有文件。
