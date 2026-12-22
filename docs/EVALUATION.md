# 评测集与回归

## 1. 目的

用一组固定的典型任务，观察「改 Prompt / 换模型 / 调评审轮次 / 改技能」对成功率、产物、质量分、token 与成本的影响，避免凭感觉调优。

## 2. 数据集

`eval/dataset.json` 是一个数组，每个任务：

```json
{
  "id": "office_pptx",
  "scene": "office",
  "prompt": "为新能源汽车出海项目制作一份 10 页 PPT，面向海外经销商，突出市场机会、本地化策略与 90 天落地路线图。",
  "expected_kind": "presentation",
  "expected_keywords": ["经销商", "本地化", "路线图"]
}
```

- `scene` 用于验证路由；`expected_kind` 校验产物类型；`expected_keywords` 在终稿 JSON 与产物预览中查找。
- 当前 8 个任务：办公 PPT/DOCX/XLSX、AIGC 分镜、Coding FastAPI/脚本、通用比较/解释。
- 新增任务时保持「典型 + 可判定」；期望关键词不要写得太细，避免把正常表达差异判成失败。

## 3. 运行

```powershell
python scripts\evaluate.py --base-url http://127.0.0.1:8010
```

带成员/管理员令牌：

```powershell
python scripts\evaluate.py --base-url http://127.0.0.1:8010 --token agent_xxx
```

限制数量或只跑一部分：

```powershell
python scripts\evaluate.py --limit 4
```

结果写入 `eval/results/<timestamp>.json`，同时打印 summary 与按场景拆分。

## 4. 指标

| 指标 | 含义 |
|---|---|
| `success_rate` | 任务状态为 succeeded 的比例 |
| `artifact_rate` | 至少有一个产物类型等于 `expected_kind` 的比例 |
| `keyword_rate` | 期望关键词在终稿/预览中命中的平均比例 |
| `avg_quality` | 评审均分（跳过评审的任务不计入） |
| `avg_tokens` | 每任务平均 token |
| `total_cost` | 总估算成本 |
| `duration_ms` | 创建到终态的实际耗时 |

按场景拆分在 `by_scene` 中。

## 5. Mock 基线（2026-12-22）

在演示模式跑 8 个任务：

```text
success_rate: 1.0
artifact_rate: 1.0
keyword_rate: 1.0
avg_quality: 8.63
avg_tokens: 12076.1
total_cost: 0.0
```

结果文件：`eval/results/20261222-021031.json`。

说明：

- Mock 输出是固定示例，这只证明「任务链路、路由、评审、技能、产物、计分」可跑通，**不代表真实模型质量**。
- 两个通用任务自动跳过评审，因此 `general.avg_quality=0.0`；`avg_quality` 只统计有评分的任务。
- 真实模型基线需要配置 `.env` 后重跑。

## 6. 训练数据导出

```powershell
python scripts\export_training_data.py --out eval/training-data.jsonl
```

- 只导出 `status=succeeded` 且存在终稿 `final` 的任务。
- 每条记录包含：任务、场景、prompt、终稿、评审历史、用户反馈、质量分、修订轮次、token/成本。
- 这是**原始数据**，不是可直接训练的 SFT 文件；后续需要清洗、去重、格式化与合规检查。
- 可用 `--min-quality 8` 只保留质量分不低于 8 的任务。

## 7. 使用建议

- 每次改 Prompt、换模型、调评审轮次/阈值、改技能后跑同一份数据集。
- 先看成功率与产物类型，再看关键词与质量分，最后看 token/成本。
- Mock 模式的评测只验证链路，不代表真实模型质量；真实模型基线需要配置 `.env` 后跑。
- 把结果文件纳入版本管理或定期归档；不要只看单次结果。
- 真实业务上线前，把生产中的典型失败任务补进数据集。
