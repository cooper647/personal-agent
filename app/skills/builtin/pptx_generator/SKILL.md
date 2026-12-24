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
3. 如果 section 带 `image`（本地 path、URL 或搜索 query），解析图片并插入该页；支持图文混排；图片失败时跳过，不影响文字内容。
4. 统一使用纸色背景、墨色文字与朱红强调色，标题使用衬线中文字体。
5. 在演讲者备注中写入该页的讲述提示，最后加一页“谢谢 / 下一步”。
6. 输出 `outputs/<标题>.pptx`，并返回产物路径与结构预览。

## 约束

- 每个 section 的要点不超过 6 条；超出时由技能自动拆页。
- 图片会统一转成 JPEG 并限制尺寸；不覆盖已有文件。
- 图片搜索词要具体；没有合适图片时宁可留白。
