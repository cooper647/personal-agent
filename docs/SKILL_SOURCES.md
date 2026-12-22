# Skill 来源与许可

调研时间：2026-12-22。星数为 GitHub 搜索/仓库页当时显示的数量，仅作选型参考。

本项目没有整仓复制第三方 skill；我们阅读其公开工作流，按本项目的 `SKILL.md` + JSON 契约重新编写了场景规划技能。每个内置规划技能的末尾也标注了主要参考来源。

## 直接阅读并参考

| 领域 | 仓库 | 星数（约） | 许可 | 参考点 |
|---|---|---|---:|---|---|
| Coding | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | 126k | MIT | 规格先行、任务拆分、TDD、评审/安全门禁 |
| Coding | [obra/superpowers](https://github.com/obra/superpowers) | 342k | MIT | brainstorming、writing-plans、TDD、评审流程 |
| Office | [OpenSenseNova/SenseNova-Skills](https://github.com/OpenSenseNova/SenseNova-Skills) | 6.1k | MIT | PPT/Excel/深度研究的阶段化工作流 |
| AIGC | [UnderleveledBuilder/awesome-short-drama-skills](https://github.com/UnderleveledBuilder/awesome-short-drama-skills) | 3.7k | CC0-1.0 | 短剧 skill 目录与分阶段选型 |
| AIGC | [zenstory-ai/drama-skills](https://github.com/zenstory-ai/drama-skills) | 6k | MIT | 剧本 → 视觉设定 → 分镜 → 视频提示词的连续生产 |
| 推理 | [dair-ai/Prompt-Engineering-Guide](https://github.com/dair-ai/Prompt-Engineering-Guide) | 81k | MIT | CoT / Self-Consistency / ReAct / ToT 等公开方法索引 |

## 作为生态参考，未直接复制

| 领域 | 仓库 | 星数（约） | 许可 | 说明 |
|---|---|---|---:|---|---|
| Office | [anthropics/skills](https://github.com/anthropics/skills) | 211k | 未检测到 LICENSE | 只参考公开 SKILL.md 结构与文档技能方向，未复制文本或代码 |
| Office | [alchaincyf/huashu-design](https://github.com/alchaincyf/huashu-design) | 33k | MIT | 演示设计方向；未复制模板/代码 |
| Coding | [mattpocock/skills](https://github.com/mattpocock/skills) | 355k | MIT | 工程技能生态参考；未直接改编具体 skill |
| AIGC | [shuohao-skills](https://github.com/eternityspring/shuohao-skills) | 7.8k | Apache-2.0 | 短剧全流程参考；未复制代码 |
| AIGC | [short-drama-factory](https://github.com/lixiaoxiao9888-create/short-drama-factory) | 853 | MIT | 付费卡点/钩子方法参考；未复制文本 |

## 本项目的内嵌形式

- `app/skills/builtin/office_planner/SKILL.md`
- `app/skills/builtin/aigc_planner/SKILL.md`
- `app/skills/builtin/coding_planner/SKILL.md`
- `app/skills/builtin/reasoning_planner/SKILL.md`

这些文件只包含我们重新编写的规划流程、检查清单和 JSON 输出约束；没有复制第三方代码、脚本或整段说明文字。若后续需要直接引入第三方 skill 的代码/模板，应逐个核对 LICENSE、保留版权声明，并避免引入 GPL/AGPL 代码到当前项目。
