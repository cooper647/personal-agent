---
name: aigc_video_prompt
description: 从 AIGC 草稿中整理一份可复制的视频提示词表（角色锁定 / 镜头提示词 / 制作注意）。
scenes: [aigc]
role: extension
triggers: [提示词, 视频, Seedance, 即梦, 可灵, MiniMax, 分镜, 生成]
version: 1.0.0
source: builtin
---

# 视频提示词扩展

输入是 AIGC 场景的草稿 JSON。不要改写主分镜；额外生成一份 `视频提示词-*.md`：

- 角色/场景锁定词；
- 每个镜头的画面、运镜、时长、台词/声音；
- 一段可直接复制的提示词；
- 原稿的 prompts / production_notes；
- 不绑定具体视频模型；如果用户指定模型，可在提示词里保留其名称。

参考 `UnderleveledBuilder/awesome-short-drama-skills`（CC0）与 `LearnPrompt/awesome-seedance`（MIT）的提示词工作流。
