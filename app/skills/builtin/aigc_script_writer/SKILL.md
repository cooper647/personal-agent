---
name: aigc_script_writer
description: 从 AIGC 草稿中整理一份可读剧本（人物 / 场次 / 镜头 / 画面 / 台词 / 运镜）。
scenes: [aigc]
role: extension
triggers: [剧本, 台词, 对白, 改编, 脚本, 场景]
version: 1.0.0
source: builtin
---

# 短剧剧本扩展

输入是 AIGC 场景的草稿 JSON。不要改写主分镜；额外生成一份 `剧本-*.md`：

- 人物表：姓名、身份、外形锚点、动机；
- 按 `scenes` 输出场次：场号、地点、时间、本场摘要；
- 按 `shots` 输出镜头：镜号、时长、画面、台词/环境声、景别与运镜；
- 保持原稿信息，不新增未提供的剧情事实。

参考 `zenstory-ai/drama-skills`（MIT）的剧本/分镜工作流。
