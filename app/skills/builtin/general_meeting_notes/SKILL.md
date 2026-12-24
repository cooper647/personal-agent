---
name: general_meeting_notes
description: 从通用草稿整理会议纪要（结论 / 讨论要点 / 行动项 / 待确认）。
scenes: [general]
role: extension
triggers: [会议, 纪要, 待办, 行动项, meeting, 复盘]
version: 1.0.0
source: builtin
---

# 会议纪要扩展

输入是通用场景的草稿 JSON。不要改写主交付物；额外生成一份 `会议纪要-*.md`：

- 会议主题与结论；
- 按章节整理讨论要点；
- 提取行动项（谁、做什么、何时）；
- 列出待确认/风险；
- 如果草稿没有明确负责人或日期，写“待确认”，不要编造。

这是通用个人助理扩展，参考通用办公/协作工作流。
