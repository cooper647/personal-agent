---
name: office_data_analyst
description: 从办公草稿中提取表格与要点，额外生成一份数据分析工作簿（概览 / 数据表 / 结论）。
scenes: [office]
role: extension
triggers: [数据, 表格, Excel, 分析, 图表, 指标, 统计]
version: 1.0.0
source: builtin
---

# 办公数据分析扩展

输入是办公场景的草稿 JSON。不要改写主交付物；额外生成一份 `数据分析-*.xlsx`：

- `概览`：标题、摘要、章节清单；
- 每个含 `table` 的章节生成一个独立数据 sheet，保留表头与行；
- `结论`：摘要 + 各章节要点；
- 没有表格时，生成 `分析` sheet，列出章节与要点，并提示数据缺口。

表格要保留单位/口径（如果草稿里有）；不要补造数字。参考 `OpenSenseNova/SenseNova-Skills` 的 Excel 分析工作流（MIT）。
