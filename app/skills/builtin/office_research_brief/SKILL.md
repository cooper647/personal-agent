---
name: office_research_brief
description: 从办公草稿中整理一份研究简报（问题 / 发现 / 证据 / 缺口 / 下一步）。
scenes: [office]
role: extension
triggers: [研究, 调研, 报告, 分析, 洞察, 市场, 行业]
version: 1.0.0
source: builtin
---

# 办公研究简报扩展

输入是办公场景的草稿 JSON。不要改写主交付物；额外生成一份 `研究简报-*.md`：

- 研究问题与结论；
- 关键发现（按章节）；
- 证据/数据表（把草稿里的表格转成 Markdown 表格）；
- 缺口、假设和下一步行动；
- 如果草稿没有数据来源，明确写“需补充证据”，不要补造。

参考 `OpenSenseNova/SenseNova-Skills` 的 deep research 流程（MIT）。
