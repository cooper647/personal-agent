# 场景规划与蒸馏数据

## 边界

我们不会抓取或复制闭源模型的私有思维链，也不会把“隐藏 CoT”作为训练数据。这里做的是**可审计的结构化推理计划**：

1. 先理解任务、受众、交付物和约束；
2. 拆解子问题，列出假设与未知；
3. 比较候选方案并选择；
4. 为每个章节规划证据；
5. 自检并输出 JSON 计划。

这份计划会写入共享黑板，作者 Agent 会参考它写初稿；评审和用户可以看到计划与决策依据。

## 场景规划技能

- `office_planner`：PPT / Word / Excel 的受众、结论、结构、数据口径与质量门禁。
- `aigc_planner`：短剧/漫剧的钩子、人物动机、情绪曲线、分镜与连续性。
- `coding_planner`：需求/验收、接口、测试、安全、文件结构与交付。
- `reasoning_planner`：跨场景的通用规划框架。
- `signature_planner`：惊艳质量规划（一句话承诺、记忆点、视觉/结构隐喻、反模式、验收）；参考公开的 GPT-6.3 Astra 提示词研究。

公开方法来源：Plan-and-Solve、ReAct、Self-Consistency、Reflexion、Tree of Thoughts，以及 `dair-ai/Prompt-Engineering-Guide` 的公开提示方法索引。详细仓库/许可见 [SKILL_SOURCES.md](SKILL_SOURCES.md)。

## 运行链路

```text
用户任务
  → 检索资料库
  → 选择场景规划 + 通用推理规划
  → 规划模型输出 reasoning_plan（JSON）
  → 写入黑板 reasoning_plan
  → 主笔草稿提示词携带该计划
  → 评审 / 修订 / 技能生成
  → final + reasoning_plan + reviews + feedback 可导出
```

- `AGENT_REASONING_PLANNER=true` 开启规划步骤（默认开启）；`params.fast=true` 时跳过。
- 规划步骤失败不会阻塞任务，会记录 warning 并继续原流程。
- 规划使用场景主笔的模型档位（通常是 MAIN）；要换更强的 teacher，改 `.env` 的 `LLM_MODEL_MAIN` 或单独部署一个 teacher 配置。

## 生成蒸馏数据

### 1. 从任务记录导出

```powershell
python scripts\export_training_data.py --out eval\training-data.jsonl
```

现在每条记录包含 `reasoning_plan` 和 `plan`（来自共享黑板）。

### 2. 生成 teacher 推理计划

```powershell
python scripts\build_distillation_data.py --limit 8 ^
  --out eval\distillation\teacher-plans.jsonl
```

脚本读取 `eval/dataset.json`，让配置的 MAIN 模型按场景规划技能输出结构化计划，并写入 chat 风格的 JSONL：

```json
{
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "{...plan json...}"}
  ],
  "plan": {...},
  "teacher_model": "..."
}
```

演示模式下会使用 Mock 规划器生成占位计划；要得到真实 teacher 数据，需要配置真实模型并关闭演示模式。

### 3. 后续训练

当前仓库只做数据准备，不包含 LoRA/DPO 训练。可以用 LLaMA-Factory / TRL 等工具读取上述 JSONL，按自己的基座模型格式转换为 SFT 数据。训练前请确认：

- teacher 模型的服务条款允许生成/使用这些数据；
- 去除个人隐私、密钥和内部资料；
- 对数据做去重、质量过滤和安全检查；
- 用 `eval/dataset.json` 做回归评测。
