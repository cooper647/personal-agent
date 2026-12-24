---
name: guizang_ppt
description: 使用 Guizang PPT Skill 的模板生成单文件 HTML 幻灯片（电子杂志 / 瑞士国际主义）。
scenes: [office]
role: deliverable
version: 1.0.0
source: builtin
---

# Guizang HTML 幻灯片

当用户要求“网页 PPT / HTML 幻灯片 / Guizang / 归藏风格 / 瑞士风”时使用。

- 上游：`third_party/guizang-ppt-skill/`（AGPL-3.0，作者歸藏 / op7418）。
- 默认风格 A：电子杂志 × 电子墨水，使用 `assets/template.html`。
- 用户提到“瑞士 / Swiss / 国际主义”时使用风格 B：`assets/template-swiss.html`。
- 输入是 office 草稿 JSON；生成单文件 HTML，保留上游的翻页、演讲者模式、备注、主题和动效。
- 每页写入稳定的 `data-slide-id`，并同步 `SPEAKER_NOTES`。
- 如果 section 带 `image`，解析图片并以 data URI 嵌入 HTML，保持单文件可离线打开；图片失败时跳过，不破坏页面。
- 不修改上游模板的 `GZ:*` 标记区；只替换 `#deck` 内容和标题/备注。
- 输出文件后缀 `.html`，可直接在浏览器打开。
