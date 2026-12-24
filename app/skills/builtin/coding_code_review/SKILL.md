---
name: coding_code_review
description: 对 Coding 草稿做结构化代码评审（文件规模 / 函数长度 / TODO / 裸 except / 调试打印 / 测试缺口）。
scenes: [coding]
role: extension
triggers: [评审, 审查, review, 重构, 代码质量, 代码审查]
version: 1.0.0
source: builtin
---

# 代码评审扩展

输入是 Coding 场景的草稿 JSON。不要改写代码包；额外生成一份 `代码评审-*.md`：

- 文件清单：路径、语言、行数；
- 自动扫描：TODO/FIXME、裸 `except:`、调试 `print()`、超长函数、明显重复；
- 测试缺口：对照 `tests` 与文件中的函数/路由；
- 给出按严重程度排序的修改建议；
- 这是启发式静态检查，不替代人工评审。

参考 `addyosmani/agent-skills` 的 code-review-and-quality（MIT）。
