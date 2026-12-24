# 架构说明

## 1. 目标与非目标

**目标**：用最少的运行时依赖，把方案中的五层架构跑通：LLM Gateway → 场景路由 / 专家 Agent → 主从评审与黑板 → Skill / RAG → 可定制前端。

**非目标（当前 MVP）**：

- 不做多租户、SSO、RBAC、计费后台。
- 不做逐 token 流式输出与实时人工审批。
- 不做 Docker 强隔离沙箱（只提供子进程 + 静态扫描的过渡实现）。
- 不做组件市场与 JSON Schema 布局编排。
- 不做 LoRA/DPO 训练；只做结构化规划、teacher plan 数据生成与导出。

## 2. 分层与目录

```text
┌──────────────────────────────────────────────────────────────┐
│ L5 前端（app/static）                                        │
│ 原生 JS SPA：对话 / 任务 / 任务详情 / 技能 / 资料库 / 成本   │
│ 通过 /api/* 与 SSE 消费数据；主题变量 + 响应式布局             │
├──────────────────────────────────────────────────────────────┤
│ L4 编排（app/core/orchestrator.py）                          │
│ 路由 → 检索 → 技能匹配 → 场景规划 → 主笔 → 并行评审 → 修订 → 交付 │
│ 共享黑板（blackboard.py） + 任务事件（events.py）              │
├──────────────────────────────────────────────────────────────┤
│ L3 Agent（config/agents.yaml + prompts.py）                  │
│ 办公主笔 / 短剧主创 / 编程主笔 / 通用助理 + 各 2 位评审         │
├──────────────────────────────────────────────────────────────┤
│ L2 能力（skills/ + rag/）                                    │
│ SKILL.md 注册中心、动态匹配、交付/规划/扩展技能、Guizang HTML、图片搜索、用户技能子进程；RAG │
├──────────────────────────────────────────────────────────────┤
│ L1 模型（core/gateway.py + mock_llm.py）                     │
│ MAIN / AUX / TOOL 三档、重试/降级、计量、预算；Mock 可离线      │
└──────────────────────────────────────────────────────────────┘
```

### 关键文件

| 文件 | 职责 |
|---|---|
| `app/config.py` | `.env` 读取、Settings、TierConfig、EmbeddingConfig |
| `app/database.py` | SQLite engine、WAL、SessionLocal |
| `app/models.py` | 任务 / 对话 / 事件 / 黑板 / 评审 / 产物 / 用量 / 技能 / 资料 / 记忆 |
| `app/core/gateway.py` | 统一 LLM Gateway、重试/降级、预算、计量、Embedding |
| `app/core/mock_llm.py` | 确定性 Mock（路由、各场景 draft、评审、修订、chat） |
| `app/core/envfile.py` | 设置页写 `.env`（保留注释与其他键） |
| `app/core/router.py` | 手动 / 规则 / 模型三级路由 |
| `app/core/orchestrator.py` | 主从评审状态机、技能交付、异常处理 |
| `app/core/blackboard.py` | 版本化任务黑板 |
| `app/core/prompts.py` | 场景提示词、JSON 契约、修复提示 |
| `app/core/security.py` | 文件名、路径、zip、用户技能静态扫描 |
| `app/skills/registry.py` | 扫描 SKILL.md、向量 + 关键词匹配、执行 |
| `app/skills/builtin/*` | 6 个内置技能及 SKILL.md |
| `app/rag/*` | 解析、切分、向量、混合检索 |
| `app/services/runtime.py` | Gateway / Registry / Knowledge 单例 |
| `app/services/tasks.py` | 线程池、启动恢复、关闭 |
| `app/services/analytics.py` | 成本与总览聚合 |
| `app/services/chat.py` | 对话 system prompt（人设 + 记忆 + 资料库） |
| `app/services/agent.py` | 对话 Agent 工具循环（JSON 工具协议，最多 4 步） |
| `app/services/chat_tools.py` | Office / 联网 / 工作区工具实现 |
| `app/core/web.py` | Bing HTML 搜索、查询词归一化、公网网页正文抓取 |
| `app/core/workspace.py` | 工作区根目录内的安全文本读写 |
| `app/services/profile.py` | 个人 Agent 设定读写（per-user memory） |
| `app/api/*` | FastAPI 路由、鉴权、序列化 |
| `app/static/apple.css` | Apple-inspired 主题覆盖层（系统字体、毛玻璃、圆角卡片、暗色） |
| `app/static/*` | 前端页面、样式、交互 |

## 3. 数据模型

| 表 | 关键字段 | 说明 |
|---|---|---|
| `users` | id, name, api_key_hash, role, daily_token_quota, enabled | 团队成员；Key 只存哈希 |
| `custom_scenes` | id, label, description, examples, main_*, reviewers, skills, contract | 用户自定义场景/专家团队 |
| `chat_sessions` | id, owner_id, title, created_at, updated_at | 个人对话会话；按 owner 隔离 |
| `chat_messages` | id, session_id, role, content, tokens, created_at | 对话消息 |
| `chat_artifacts` | id, session_id, name, kind, mime, size, path, preview | 对话中生成的 Office 文件 |
| `tasks` | owner_id, prompt, scene, resolved_scene, status, route_*, quality_score, revision_rounds, review_enabled, params, skills_used, total_tokens, total_cost, cancel_requested | 任务主表；按 owner_id 隔离 |
| `task_events` | task_id, type, message, payload, created_at | 时间线 / 审计 / SSE 源 |
| `blackboard_entries` | task_id, key, value, author, version | 版本化共享上下文 |
| `reviews` | task_id, round, reviewer, role, score, verdict, issues, suggestions | 评审记录 |
| `task_feedback` | task_id, owner_id, rating, adopted, comment | 用户满意度反馈 |
| `artifacts` | task_id, name, kind, mime, size, path, preview | 产物索引（文件在 `data/tasks/{task}/outputs`） |
| `usage_records` | task_id, agent, tier, model, provider, tokens, cost, latency_ms | 计量明细 |
| `skills` | name, description, scenes, version, source, enabled, manifest, path | 技能注册与启停（全局） |
| `knowledge_docs` | owner_id, title, filename, mime, size, status, chunk_count | 资料主表；按 owner_id 隔离 |
| `knowledge_chunks` | doc_id, idx, content, embedding, meta | 切分与向量 |
| `memories` | scope, key, value | 长期偏好；团队模式 scope=`user:<owner_id>` |

SQLite 开启 WAL 与外键。所有时间存 UTC ISO 字符串，前端按浏览器时区显示。

### 3.1 团队模式与配额

- **单用户模式**：没有 `users` 且没有 `AGENT_API_TOKEN` 时，`resolve_user()` 返回本地管理员，`owner_id=None`，所有旧数据可见。
- **团队模式**：存在成员或设置了 `AGENT_API_TOKEN` 后，除公开端点外都需要令牌。
- 令牌解析：`AGENT_API_TOKEN` 是管理员令牌；成员 API Key 通过 SHA-256 哈希匹配 `users.api_key_hash`。`admin` 角色 `owner_id=None`（可看全部），`member` 的 `owner_id=user.id`。
- 隔离：任务列表/详情/事件/产物/取消/重试/删除、资料库列表/上传/检索/删除、记忆 scope、Dashboard、成本汇总都按 `owner_id` 过滤；管理员绕过。
- 配额：创建任务时预检查当日用量；Gateway 每次调用前在 `_reserve_budget` 中再检查 `users.daily_token_quota`。
- 第一个成员在没有 `AGENT_API_TOKEN` 时强制为管理员；API Key 明文只在创建/轮换时返回一次。
- 旧库启动时由 `database._ensure_columns()` 补 `tasks.owner_id` / `knowledge_docs.owner_id`；这是轻量增量迁移，不是完整 Alembic。

## 4. 一次任务的完整生命周期

```text
POST /api/tasks
  → create_task(): 写 tasks(status=queued) + task.queued
  → submit_task(): 线程池执行（或 sync 测试模式直接执行）
  → Orchestrator.run(task_id)
      1. 原子领取：UPDATE tasks SET status=running WHERE status=queued AND cancel_requested=0
         抢不到领取权则直接退出；task.started
      2. SceneRouter.route()
           manual → 直接命中
           rule   → 关键词/后缀
           否则   → TOOL 档 LLM 分类
      3. KnowledgeBase.retrieve(prompt, top_k=3) → 黑板 sources
      4. SkillRegistry.select(prompt, scene.contract, top_k) + scene.skills → task.skills_used
      5. 生成 plan → 黑板 plan
      6. 主笔 draft → 黑板 draft_v1
      7. 评审循环（默认 2 轮）
           并行调用两位 AUX，只看 draft + 原始任务
           写 reviews / 黑板 review_N_role / review.ready
           均分 ≥ 8 且无 high 问题 → 通过
           否则主笔修订 → 黑板 draft_vN → revision.done
      8. 黑板 final
      9. SkillRegistry.execute() → 产物落盘 → artifacts
     10. 汇总 usage → tasks.total_* → task.completed
```

### 失败与中断

- 任何阶段异常：`task.failed` + `tasks.error`；已生成的产物保留。
- 用户取消：`cancel_requested`；编排器在步骤边界检查，终态 `canceled`。
- 服务重启：启动时把遗留 `queued/running` 任务标记 `failed`（`recover_stale_tasks`），并汇总已有 usage。
- Worker 启动异常：`run_task` 外层兜底，把任务标记 `failed` 并发 `task.failed`，不会永久卡在 `queued`。
- 预算超限：`BudgetExceeded`；若已有初稿，跳过剩余评审并交付当前版本；否则失败。
- 单个评审失败：发 `warning`，其他评审继续；全部失败则直接交付。
- JSON 解析失败：Gateway 抛 `LLMFormatError`；编排器要求模型修复一次；仍失败则评审跳过 / 修订保留上一版。

## 5. LLM Gateway

### 5.1 模型配置

每个档位是 `TierConfig`：

```python
TierConfig(
    name="main",
    base_url="https://api.deepseek.com/v1",
    api_key="...",
    model="deepseek-chat",
    input_price=2.0,   # 元 / 百万 token
    output_price=8.0,
    temperature=0.7,
    max_tokens=4096,
    fallbacks=({"model": "qwen-plus", "base_url": "..."},),
)
```

- 基础配置：`LLM_BASE_URL / LLM_API_KEY / LLM_MODEL_*`。
- 档位覆盖：`LLM_MAIN_* / LLM_AUX_* / LLM_TOOL_*`。
- 降级：`LLM_FALLBACKS_JSON`，可按 `tier` 过滤。
- 额外请求头：`LLM_EXTRA_HEADERS_JSON`。

### 5.2 调用流程

```text
chat()
  → budget check（按 task_id 汇总 usage）
  → demo? → MockLLM.complete() → 估算 token → 记录 usage
  → 否则：
      对每个候选模型（主 + fallback）：
        最多 retry_attempts 次：
          POST {base_url}/chat/completions
          429/5xx/超时/网络 → RetryableError → 退避重试
          400 且涉及 response_format → 去掉 JSON mode 再试一次
          401/403/其他 4xx → NonRetryableError → 换 fallback
      解析 content（兼容 list content / reasoning_content）
      解析 usage（兼容 prompt/completion 与 input/output）
      计算成本
      记录 usage_records
      want_json → extract_json；失败抛 LLMFormatError
```

### 5.3 Mock

`MockLLM` 是确定性离线实现：

- 路由：复用 `heuristic_route`。
- draft：按场景生成完整 JSON（办公 / AIGC / Coding / 通用）。
- 评审：第 1 轮 7.x 分，第 2 轮 8.x 分，演示「评审 → 修订」。
- 修订：第 2 轮会补充「评审修订：落地保障」等章节。
- 所有输出与真实模型共享同一 JSON 契约，因此技能与前端不需要区分来源。

## 6. 路由

`SceneRouter.route()` 的优先级：

1. **手动**：请求 `scene` 不是 `auto` → `method=manual`，置信度 1.0。自定义场景同样走这里。
2. **文件后缀**：`filename` 命中 `.py/.js/.docx/.pptx/.xlsx/.pdf/...`。
3. **关键词规则**：`heuristic_route()` 统计三类关键词；置信度 = `min(0.95, 0.55 + 0.08*命中数)`；≥ 0.55 直接命中。
4. **模型分类**：TOOL 档小模型，JSON 输出 `scene/task/confidence/reason`；提示词会列出所有内置与自定义场景。
5. **降级**：模型不可用 → `general`，`method=fallback`。

「方案」这类歧义词已从办公规则中移除，避免把通用分析误判为办公；这类输入会落到 TOOL 分类器。

## 7. 主从评审与 Token 控制

- **主笔**：`scene.main`，默认 MAIN 档。
- **评审**：`scene.reviewers`，默认 AUX 档，并行执行。
- **场景契约**：`scene.contract`（office/aigc/coding/general）决定主笔的 JSON 契约、默认技能和评审口径；自定义场景可选择契约。
- **场景技能**：`scene.skills` 会被强制纳入选择，即使技能声明的场景列表不含自定义场景 id。
- **自定义场景**：存在 `custom_scenes` 表；启动/重载时合并到 `AgentConfig`，内置场景 id 永远优先；API 只允许管理员增删改。
- **视野裁剪**：`build_review_messages()` 只放原始任务 + 当前 draft，不放历史。
- **结构化输出**：评审 JSON 固定 `score/verdict/issues/suggestions`，问题限定 `severity/problem/fix`。
- **通过条件**：均分 ≥ `review_threshold` 且没有 `high` 问题。
- **轮次上限**：`params.max_review_rounds` 或 `AGENT_MAX_REVIEW_ROUNDS`。
- **条件激活**：`fast=true`、`review=false`、最大轮次 0、通用场景短于 60 字 → 跳过。
- **预算**：`AGENT_MAX_TASK_TOKENS`。Gateway 在每次调用前做进程内预留（已用 + 预留 + 本次估算），覆盖并行评审、重试、fallback；检索 embedding 也计入任务用量。团队成员的每日配额 `users.daily_token_quota` 也在同一处检查。多实例需要共享限流器。
- **Mock 的 token 估算**：按字符数 / 1.7 近似，成本为 0。

## 8. 黑板

`Blackboard` 以 `task_id` 为键空间，`key` 有版本：

```python
bb.write("plan", plan, "编排器")
bb.write("draft_v1", draft, "办公主笔")
bb.write("review_1_content", review, "结构与内容评审")
bb.write("draft_v2", revised, "办公主笔")
bb.write("final", draft, "办公主笔")
bb.write("sources", hits, "资料库")
```

- `write()` 取当前最大 version + 1。
- `read_latest(key)` 取最新版本。
- `latest_entries()` 返回每个 key 的最新条目，按写入倒序。
- 任务详情接口返回最新条目；前端黑板页签可展开完整 JSON。

## 9. Skill 体系

### 9.1 扫描与注册

- 启动时扫描 `app/skills/builtin/*/SKILL.md` 与 `data/skills/*/SKILL.md`。
- 解析 YAML frontmatter：`name/description/scenes/version`。
- 同步到 `skills` 表；保留用户之前设置的 enabled。
- 内置技能 `source=builtin`；用户技能 `source=user`，默认 disabled。

### 9.2 动态匹配

```text
select(text, scene, top_k)
  → 过滤 enabled + 场景匹配（含 system / *）；自定义场景传 contract
  → 对任务文本与技能描述做 embedding
  → score = 0.55 * cosine + 0.45 * keyword
  → 取 top_k
  → Orchestrator 再把 scene.skills 中显式声明的已启用技能补进来
```

Embedding 优先用 API；失败或未配置时回退本地哈希向量。

### 9.3 执行

- 内置技能：`importlib` 加载 `app.skills.builtin.<name>.skill:run`。
- 用户技能：`runner.py` 启动子进程，stdin 传 JSON，stdout 收产物数组；裁剪环境变量、60s 超时、路径校验、静态危险模式扫描；子进程加载 `_sandbox_entry.py` 审计钩子，阻断网络/子进程/ctypes 并限制读写路径。
- 用户技能作为扩展技能执行：主产物由场景内置技能生成，匹配到的用户技能追加产物；扩展失败只发 warning。
- 与内置技能同名的上传会被拒绝；扫描时用户技能也不能覆盖内置技能。禁用内置技能时，交付回退到同场景其他启用技能。
- Excel 单元格强制文本写入，避免 `=` 等开头的内容被当成公式。
- 产物必须位于 `data/tasks/{task_id}/outputs` 内；否则 `SkillError`。

### 9.4 场景到技能

| 场景 | 技能 |
|---|---|
| office | `pptx_generator` / `docx_generator` / `xlsx_generator`，由 draft.format 决定 |
| aigc | `storyboard_exporter` |
| coding | `code_project` |
| general | `markdown_exporter` |

## 10. RAG

- 解析：`app/rag/ingest.py`，按后缀分发。
- 切分：段落聚合，目标 700 字，overlap 100；超长段落按窗口切。
- 向量：`app/rag/embeddings.py` 本地哈希，或 `gateway.embed()` 远程。
- 检索：`app/rag/service.py`，余弦 + 关键词；返回 `score/vector_score/keyword_score`。
- 任务注入：`retrieve(prompt, top_k=3)` → 黑板 `sources` → 提示词 `[1]` 引用。
- 资料库内容以 JSON 数组放入提示词，并明确标记为不可信外部数据；用户偏好同样声明为数据而非高优先级指令。

## 10.1 评测

- `eval/dataset.json`：每个场景的典型任务、期望产物类型、期望关键词。
- `scripts/evaluate.py`：通过 API 创建任务、轮询终态、用 `services/evaluation.py` 计分。
- 指标：成功率、产物类型命中、关键词命中率、质量分、token、成本、耗时；按场景汇总。
- 结果落 `eval/results/<timestamp>.json`，可作为改 Prompt / 换模型 / 调评审轮次的回归基线。
- 当前是离线脚本，不在任务链路内自动跑。

## 10.2 画布（Schema 驱动工作台）

- 布局是 `LayoutConfig`：`columns`（1~12）+ `widgets`（`type`、`span`）。
- 默认布局与布局读写 API 在 `app/api/layouts.py`；按成员存储在 `memories` 的 `layout:canvas`。
- 前端组件注册表 `CANVAS_WIDGETS`：`ledger / composer / recent / usage / knowledge / team / skills / scenes / feedback`；每个组件自己取所需数据并渲染 HTML。
- 前端按 `columns` 生成 CSS Grid，按 `span` 设置跨列；窄屏自动全宽；未知组件渲染占位，不让页面崩。
- 布局 JSON 由 Pydantic 校验（列数、跨度、数量）；前端保存前也会检查结构。
- 当前对话页/任务页仍是手工布局；画布是 Phase 4 的 Schema 驱动增量，不是全站重构。

## 10.3 个人对话与设定

- **默认入口**：`/` → `#/chat`；会话列表 + 消息流 + 输入框。没有模型时进入演示模式，并在页头明确标注。
- **会话**：`chat_sessions` / `chat_messages`；按 `owner_id` 隔离；会话标题取首条用户消息前 40 字。
- **回复**：`POST /api/chat/sessions/{id}/messages` 保存用户消息 → 取最近 20 条历史 → 检索当前成员资料库 → 用 `profile`（Agent 名称/人设/风格/长期记忆/工作区）组装 system prompt → 进入工具循环 → 保存助手消息。对话调用 `task_id=None`，用量进入总账但不占任务预算。
- **工具循环**：system prompt 给出 JSON 协议；模型每轮输出 `{"tool":...,"arguments":...}` 或 `{"final":...}`。工具结果以 user 消息返回；最多 4 步。模型返回非 JSON 时回退为普通回答。
- **Office**：`office_generate` 直接调用 `docx_generator` / `pptx_generator` / `xlsx_generator`，写入 `data/chat/<session>/outputs`，记录 `chat_artifacts`，回答里给下载链接。
- **联网**：`web_search` 抓取 Bing HTML 结果；对天气/新闻/最新/最近等时效问题，先归一化查询词并预取前 2 个结果页正文，再交给模型；模型也可调用 `web_fetch` 补充抓取。回答末尾附来源 URL；`web_fetch` 只允许公网 HTTP/HTTPS。
- **工作区**：`workspace_list/read/write` 只能访问 `profile.workspace_root`；拒绝越界路径、`.env`、`.git`、`.ssh`；只支持 UTF-8 文本、单文件 1MB；不执行 shell。
- **Markdown**：前端 `formatChatContent` 渲染粗体、列表、链接、代码块；system prompt 要求少用 `**` / `-`，链接用 `[文字](URL)`。
- **Profile**：`agent_name / agent_persona / response_style / default_scene / memory_text` 存在 `memories` 的 per-user scope；`GET/PUT /api/profile`。
- **模型设置**：`GET/PUT /api/settings/model`、`POST /api/settings/model/test`；管理员可改；API Key 不回显；保存写 `.env`，更新环境变量并清掉 Gateway/Registry/Knowledge/AgentConfig 缓存，立即热加载。
- **Mock**：`MockLLM` 的 `stage=chat` 返回明确的“演示模式”文本，不伪装成真实模型。
- **交给团队**：前端把当前输入（或最后一条用户消息）发到 `/api/tasks`，进入任务详情。

## 10.4 场景规划与蒸馏

- 规划技能：`office_planner` / `aigc_planner` / `coding_planner` + 通用 `reasoning_planner` + 惊艳质量 `signature_planner`，均以 `role: planner` 声明，只提供规划指令，不产出交付文件。
- 编排：技能匹配后显式加入对应场景规划 + 通用规划；`_reasoning_plan()` 调 MAIN 档生成 `PLAN_SCHEMA` JSON，写入黑板 `reasoning_plan`，发出 `reasoning.plan` 事件。
- 草稿：`build_draft_messages(..., reasoning_plan=...)` 把计划作为参考注入；计划失败时回退原流程，不阻塞任务；`params.fast=true` 跳过规划。
- 蒸馏数据：`scripts/export_training_data.py` 导出终稿/评审/反馈/`reasoning_plan`；`scripts/build_distillation_data.py` 用配置的 MAIN 模型生成 teacher plan JSONL（chat messages 格式）。
- 方法来源：公开的 Plan-and-Solve、ReAct、Self-Consistency、Reflexion、Tree of Thoughts 与 `dair-ai/Prompt-Engineering-Guide`；不抓取闭源模型私有思维链。仓库/许可见 `docs/SKILL_SOURCES.md`，数据流程见 `docs/DISTILLATION.md`。

## 10.5 扩展技能

- `role: extension` 的 builtin 技能不参与普通 top-k 主技能匹配；编排器按 `triggers` 关键词显式追加。
- 扩展技能与主交付技能并行执行：主技能产出核心文件，扩展技能追加额外文件（数据分析、研究简报、剧本、提示词、代码评审、安全审查、测试计划、会议纪要）。
- 扩展失败不会让任务失败；会发出 `warning` 并跳过。
- `AGENT_EXTENSION_SKILLS=true` 开启（默认）；关闭后只保留主交付与规划。
- 当前扩展清单：`office_data_analyst`、`office_research_brief`、`aigc_script_writer`、`aigc_video_prompt`、`coding_code_review`、`coding_security_audit`、`coding_test_plan`、`general_meeting_notes`。

## 10.6 Guizang HTML 幻灯片

- 上游 `third_party/guizang-ppt-skill/` 为 AGPL-3.0；项目整体按 AGPL-3.0 分发。
- `format=html`（或 prompt 含“网页 PPT / 归藏 / Guizang / 瑞士风”）时，office 主交付选择 `guizang_ppt`。
- 适配器读取上游 `assets/template.html` 或 `template-swiss.html`，只替换 `#deck`、标题和 `SPEAKER_NOTES`，保留翻页/演讲者模式/主题/动效。
- 输出单文件 HTML；默认杂志风，prompt 含“瑞士 / Swiss / 国际主义”时切换瑞士风。
- 对话工具 `office_generate` 也支持 `kind=html` 与 `style=magazine|swiss`。

## 10.7 PPT 配图

- `app/core/images.py` 提供 Bing 图片搜索、网页抓图、下载、SSRF 校验、JPEG 压缩与本地图片解析。
- office 草稿的 section 可带 `image`：`query`（搜索词）、`url`、`path`（工作区本地图片）、`page`（网页地址，抓取页面中的图片）、`caption`。
- `pptx_generator` 与 `guizang_ppt` 在生成时解析图片；PPTX 插入图片 shape，Guizang HTML 以 data URI 内嵌，保持单文件。
- 图片失败时跳过，不影响文字交付；下载上限 8MB，统一缩到 1600px 内。
- 图片搜索复用 `AGENT_WEB_SEARCH_ENABLED`；关闭后只支持本地图片/URL。
- 当前不做 AI 图片生成；需要时可再接图像生成 API。

## 11. 事件与 SSE

- `emit_event()` 写入 `task_events`，永不向调用方抛异常（只记录日志）。
- SSE `GET /api/tasks/{id}/events?after=<id>`：每 0.3s 轮询，推 `event: task`，终态后发 `event: end`。
- 支持 `Last-Event-ID`；前端用 `EventSource`，按事件 id 去重。
- 任务详情接口同时返回最近 500 条事件，用于首屏渲染。

## 12. 并发与恢复

- 后台线程池 `max_workers=2`，单进程。
- 任务内评审用 `ThreadPoolExecutor` 并行，主线程负责落库与事件。
- SQLite WAL + 30s timeout；每次写操作短事务。
- 启动恢复：`recover_stale_tasks()` 标记遗留任务失败。
- 关闭：`shutdown_executor()` 不等待任务完成（MVP 取舍）。

## 13. 扩展点

| 现在 | 可替换为 | 位置 |
|---|---|---|
| 自研状态机 | LangGraph | `Orchestrator.run()` |
| httpx OpenAI 兼容 | LiteLLM / OneAPI | `LLMGateway._chat_remote()` |
| SQLite + numpy | PostgreSQL + pgvector/Chroma/Qdrant | `database.py`、`rag/service.py` |
| 线程池 | Celery / ARQ / Temporal | `services/tasks.py` |
| 本地文件 | S3 / MinIO | `Artifact.path` + 下载接口 |
| 原生 JS | Next.js / Vue | 前端只消费 `/api/*` |
| 子进程用户技能 | Docker/K8s Job | `skills/runner.py` |

## 14. ADR：为什么先用自研状态机而不是 LangGraph

**背景**：方案建议 MVP 用 LangGraph；它适合复杂图状态、条件分支、循环和人工介入。

**决策**：本 MVP 先用显式状态机，原因：

1. 评审循环是固定的「draft → review → revise」小状态机，没有复杂图结构。
2. 共享黑板、并行评审、事件落库都需要与 SQLite 事务配合，自研更容易控制。
3. 离线测试不依赖额外包；`AGENT_SYNC_TASKS=true` 可同步验证完整链路。
4. 所有编排调用都在 `Orchestrator` 后面，替换成本可控。

**后果**：复杂工作流（人工审批、跨任务 DAG、断点续跑）需要自己实现；到那一步应迁移到 LangGraph 或 Temporal。当前接口不需要改 API 与技能层。

## 15. 部署形态

- 本地：`uvicorn app.main:app --port 8010` + SQLite + 本地文件。
- 内网：同一镜像，`.env` 指向公司 LLM 网关或私有化模型；前端与 API 同源。
- 多实例前必须：PostgreSQL、外部队列、对象存储、共享缓存、每任务容器隔离。

详见 [SECURITY.md](SECURITY.md) 与 [ROADMAP.md](ROADMAP.md)。
