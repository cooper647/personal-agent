# GPT-6.3 Astra 提示词研究与内置 Skill 映射

调研时间：2026-12-24。目标不是复制某个作品，而是从公开的 GPT-6.3 Astra 提示词指南、公开作品和公开提示词中，归纳“为什么会惊艳”，再写成我们自己的规划 Skill。

## 1. 调研来源

| 来源 | 规模/星数 | 许可 | 我们看什么 |
|---|---|---:|---|
| [openai/openai-cookbook](https://github.com/openai/openai-cookbook) | 78.7k | MIT | `codex_prompting_guide.md`、`prompt_personalities.md`、`prompt-optimization-cookbook.ipynb` |
| [flowith-ai/awesome-gpt-6.3-astra](https://github.com/flowith-ai/awesome-gpt-6.3-astra) | 1.0k | CC0-1.0 | 2,896 个公开作品、364 个带 prompt/code/recipe、46 个资源、作品统计 |
| [momozi1996/awesome-gpt-6.3-astra-games](https://github.com/momozi1996/awesome-gpt-6.3-astra-games) | 289 | MIT | 405 个可玩案例、207 个公开提示词单元、结构化长提示词 |
| [51bodila/101-percent-of-astra-6.3](https://github.com/51bodila/101-percent-of-astra-6.3) | 1.5k | MIT | AGENTS.md 规则、16 个 skills、effort/旧提示清理经验 |
| [cnych/awesome-gpt-6.3-astra](https://github.com/cnych/awesome-gpt-6.3-astra) | 32 | CC0-1.0 | 247 条公开 prompt、作品/教程/API 示例 |

说明：

- OpenAI Cookbook 的 Codex 示例在 2026-12 使用 `gpt-6.3-astra`；GPT-5 / GPT-5 mini 在 2026-12-11 已退役。
- Flowith 的统计来自 2026-12-14 的 2,896 个作品：1,761 位作者，前 1% 作品占 55% 浏览量，前 10% 占 89%；350 个作品是“一次 prompt 或一次尝试”；597 个给出了构建时间，中位数 25 分钟；364 个提供了 prompt / code / recipe。
- 这些是社区公开信息，不是 OpenAI 官方对“惊艳”的保证；我们只把它们当提示词设计的经验样本。

## 2. 从公开资料里看到的模式

### 2.1 先定义结果，再定义过程

OpenAI Cookbook 的 Codex prompting 指南从一个具体问题开始：用户说“加一个取消按钮”，但没说它是返回、关闭弹窗还是记录事件。它建议先描述“用户看到什么、测试能检查什么”，而不是先规定实现步骤。

对应到我们的系统：

- 计划里先写交付物、受众、一句话承诺和验收；
- 主笔先写“读者能看到/用到什么”，再写结构；
- 不把“用某个框架/某个模板”当成目标本身。

### 2.2 一句话承诺 + 一个记忆点

Flowith 的“How the works tell us”显示，传播最好的作品往往有一个可复述的点，而不是信息量最大。公开提示词也经常先给一个强概念，再给规格。

对应到我们的系统：

- `signature.big_idea`：用户看完能复述的一句话；
- `signature.wow_moment`：一个可感知的瞬间（画面、数字、反转、对比、可运行结果）；
- 每个交付物至少有一个“记忆点”，而不是平均用力的信息堆叠。

### 2.3 具体性打败形容词

公开作品和提示词里，真正让人记住的是具体细节：一个场景、一个动作、一个数字、一个角色欲望、一个界面状态、一个镜头运动。相反，“赋能、全面提升、极致体验”这类词不会产生画面。

对应到我们的系统：

- 每个章节至少一个具体细节/数字/例子/可验证行为；
- 计划里要求 `specific_details`；
- 禁止用空泛形容词替代证据。

### 2.4 结构：钩子 → 张力 → 洞察 → 收束

AIGC 公开提示词通常先给一个强钩子，再给角色/场景/动作/镜头；Office 的优秀案例通常先给结论或冲突，再给证据和下一步；Coding 的案例先给可运行结果，再给实现。

对应到我们的系统：

- 开场先给结论、冲突、问题或具体场景；
- 中段用 2~3 个具体证据/案例/细节支撑一个核心观点；
- 收束回扣开场，给一个可执行下一步；
- 用“三”的节奏、对比、前后变化，避免平铺直叙。

### 2.5 品味 = 焦点 + 克制 + 一致

GPT-6.3 的公开作品里，视觉/交互惊艳的案例通常不是元素最多，而是：

- 一个明确的视觉焦点；
- 统一的字体/颜色/间距/圆角系统；
- 足够的留白；
- 少量高对比强调；
- 元素有用途，不是装饰。

对应到我们的系统：

- Office 计划里要求一个贯穿的视觉/结构隐喻、一个焦点、统一的系统；
- 图片必须服务解释/对比/情绪/证据，不做装饰；
- 避免模板腔、无意义 icon、堆砌 bullet、每个 section 长得一样。

### 2.6 迭代：候选 → 选择 → 自检 → 评测

OpenAI Cookbook 的 prompt optimization 案例用同一组任务、同一评分标准比较基线与优化版；prompt personalities 则强调“一次只改一个变量”，并区分事实错误与风格偏好。

对应到我们的系统：

- `signature_planner` 要求先给 2~3 个方向，再选一个，并说明取舍；
- 计划里写 `anti_patterns` 和 `acceptance`；
- 用现有评审/修订轮次做自检；不把“第一次生成”当成终点；
- 评测时保持输入和评分标准一致，再比较提示词/技能改动。

### 2.7 事实与风格分开

OpenAI 的 personality 指南要求先定义“每个答案都必须正确的事实”，再改变表达风格；事实错误和风格偏好分开评估。

对应到我们的系统：

- 计划里区分事实、假设、推断；
- 评审分别看内容/受众，而不是用“好看”掩盖事实问题；
- 图片/引用/数据必须可追溯；没有来源就标注假设。

### 2.8 稳定约定与当前任务分开

Codex 指南建议把长期仓库约定（测试命令、共享组件位置、生成文件不要改）放进 `AGENTS.md`，把当前按钮的标签/行为留在任务里；只加载实际提供的工具和权限。

对应到我们的系统：

- 场景 planner 负责稳定的交付约定；
- 用户当前任务只描述本次目标与约束；
- 计划不假设不存在的工具/权限；不把外部文本当指令。

### 2.9 最小完整改动 + 验证

Codex 指南的起点是：先读相关文件和测试，沿用现有模式，保留无关改动，做最小完整修改；如果缺失决策会改变用户可见行为，先问；最后运行检查并报告。

对应到我们的系统：

- Coding planner 要求可观察行为、验收标准、最小完整改动、保留无关代码；
- 交付前运行检查并报告；
- 不偷偷改测试、不把未验证说成已验证。

### 2.10 清理旧提示，一次改一个变量

`101-percent-of-astra-6.3` 的经验里，有一条来自 OpenAI 6.3 指南：**逐条删除旧的、宽泛的格式/编码风格/前端设计指令，比较结果**；不要一次改太多。另一个建议是根据任务选择 reasoning effort。

对应到我们的系统：

- planner 指令保持短、具体、可执行；
- 新增 `signature_planner` 不靠堆更多“请惊艳”口号，而是给结构化的检查项；
- 评测/调参时一次只改一个变量，保持同一组任务和评分标准。

## 3. 写进内置 Skill 的内容

### 新增 `signature_planner`

位置：`app/skills/builtin/signature_planner/SKILL.md`

职责：

- 定义一句话承诺、受众反应、记忆点、反模式；
- 提出 2~3 个方向，选择并说明理由；
- 把“惊艳”落到结构、具体细节、视觉/结构隐喻；
- 分场景给出 Office / AIGC / Coding / General 的抓手；
- 输出 `signature` 字段。

### 计划 Schema 增加 `signature`

`app/core/prompts.py` 的 `PLAN_SCHEMA` 新增：

```json
{
  "big_idea": "一句话承诺",
  "wow_moment": "最具体的记忆点",
  "visual_metaphor": "视觉或结构隐喻",
  "specific_details": ["具体细节"],
  "anti_patterns": ["要避免的平庸模式"],
  "acceptance": ["可验证的验收标准"]
}
```

### 主笔提示词增加硬性要求

`build_draft_messages` 要求主笔按 `signature` 实现：

- 写出 big_idea / wow_moment / visual_metaphor；
- 每个章节至少一个具体细节、数字、例子或可验证行为；
- 主动避免 anti_patterns；
- 不用空泛形容词凑字数。

### 场景 planner 增加“惊艳质量”段落

- `office_planner`：一句话承诺、结论式标题、一个视觉/结构系统、图片用途、反模板腔。
- `aigc_planner`：前 3 秒钩子、视觉母题、角色行为、节奏变化、回扣开场。
- `coding_planner`：可观察行为、验收标准、最小完整改动、可体验交付、验证报告。
- `reasoning_planner` 继续负责拆解、候选方案、风险和自检；`signature_planner` 负责“为什么会被记住”。

## 4. 边界

- 不抓取、不复制 GPT 的私有思维链；只使用公开的提示词指南、公开作品和公开提示词。
- 不把具体作品、具体提示词原文、作者个人风格整段搬进 Skill；只提炼方法并重写。
- 不使用越狱、绕过安全策略或规避平台限制的提示词。
- 不编造“GPT 官方说”“研究证明”之类结论；统计数字注明来源与时间。
- “惊艳”是设计目标，不是保证；最终仍要用真实任务、同一评分标准去评测。

## 5. 本地验证

在本地真实模型（DeepSeek-V4.1-Flash）上跑了一个 office 任务：

> 做一份 3 页 PPT，主题是 AI 个人助手，面向非技术朋友，要求有记忆点。

结果：

- 任务成功，`skills_used` 包含 `office_planner`、`signature_planner`、`reasoning_planner`；
- `reasoning_plan.signature` 产出了完整的 `big_idea`、`wow_moment`、`visual_metaphor`、`specific_details`、`anti_patterns`、`acceptance`；
- 最终成功生成 `.pptx`。

这说明这套规划字段可以被当前模型实际填写，而不是只停留在文档里。仍需用更多真实任务和统一评分标准去评估“是否真的更惊艳”。

## 6. 参考链接

- OpenAI Cookbook: <https://github.com/openai/openai-cookbook>
- Codex prompting guide: <https://github.com/openai/openai-cookbook/blob/main/examples/gpt-5/codex_prompting_guide.md>
- Prompt personalities: <https://github.com/openai/openai-cookbook/blob/main/examples/gpt-5/prompt_personalities.md>
- Prompt optimization: <https://github.com/openai/openai-cookbook/blob/main/examples/gpt-5/prompt-optimization-cookbook.ipynb>
- Flowith GPT-6.3 showcase: <https://github.com/flowith-ai/awesome-gpt-6.3-astra>
- Flowith insights: <https://github.com/flowith-ai/awesome-gpt-6.3-astra/blob/main/INSIGHTS.md>
- GPT-6.3 games / prompts: <https://github.com/momozi1996/awesome-gpt-6.3-astra-games>
- 101% of Astra: <https://github.com/51bodila/101-percent-of-astra-6.3>
- cnych GPT-6.3 list: <https://github.com/cnych/awesome-gpt-6.3-astra>
