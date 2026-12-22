---
name: xlsx_generator
description: 当用户需要生成可下载的 Excel 表格（.xlsx）时使用本技能，例如数据汇总、经营分析表、计划排期表、预算表。输入办公初稿 JSON 中的 sections/tables，输出带表头样式与冻结窗格的工作簿。
scenes: [office]
version: 1.0.0
input: office draft JSON
output: outputs/<标题>.xlsx
---

## 使用步骤

1. 读取初稿中的 `sections`，把每个含 `table` 的章节写成一个工作表。
2. 第一个工作表“大纲”记录章节与要点，便于快速浏览。
3. 表头使用墨色底、白色字，数据行使用斑马纹，冻结首行并自适应列宽。
4. 输出 `outputs/<标题>.xlsx`，并返回产物路径与结构预览。

## 约束

- 工作表名称会清洗并截断到 31 个字符；不覆盖已有文件。
- 没有表格时，仍然生成“大纲”工作表，避免空工作簿。
