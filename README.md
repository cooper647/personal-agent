# Zode-Agent · Personal Agent Studio

![Zode-Agent Logo](screenshots/zode-logo.png)

> 你的个人 Zode-Agent：打开就能聊，模型、人设、记忆和文件都由你掌控。  
> 需要多 Agent 协作时，再把任务「交给团队」：场景路由、主笔产出、AUX 评审、共享黑板、Skill 落盘与成本账本。

![个人对话工作台](screenshots/01-chat.png)

这是按《专属 Agent 系统建设方案.md》落地的**个人 Agent 工作台**。默认打开就是对话；未配置模型时进入演示模式，在「设置」里填入任意 OpenAI 兼容模型即可切换真实模型。

---

## 一、现在能做什么

| 能力 | 状态 | 说明 |
|---|---|---|
| 统一 LLM Gateway | ✅ | MAIN / AUX / TOOL 三档；重试、超时、降级、token 计量、成本估算、任务级预算 |
| 场景路由 | ✅ | 手动指定 > 文件后缀/关键词规则 > TOOL 小模型分类；支持自定义场景 |
| 自定义场景 / 专家编辑器 | ✅ | 在「场景」页新增/编辑/删除场景：主笔、人设、评审团队、技能、输出契约；无需改代码 |
| Schema 驱动画布 | ✅ | 「画布」页布局是 JSON，内容由组件注册表渲染；组件包括账本/输入/任务/成本/资料/团队/技能/场景/反馈；按成员保存 |
| 流式输出 | ⚠️ | 任务级 SSE 事件已实时推送；尚未做逐 token 流 |
| 专家 Agent 体系 | ✅ | 办公 / AIGC 短剧 / Coding / 通用四个场景域，主笔 + 2 位评审，声明式 `config/agents.yaml` |
| 主从协作与评审闭环 | ✅ | 主笔初稿 → 两位 AUX 独立评审（只看初稿）→ 最多 2 轮修订 → 均分 ≥ 8 交付 |
| 共享黑板 | ✅ | `plan / draft_vN / review_N_* / final / sources`，版本化、作者、时间可查 |
| Skill 体系 | ✅ | `SKILL.md` 自描述；启动扫描；按任务动态匹配 top-k；内置 7 个交付技能 + 5 个规划技能 + 8 个扩展技能 |
| 场景规划技能 | ✅ | `office_planner` / `aigc_planner` / `coding_planner` / `reasoning_planner` / `signature_planner`；先产出可审计计划，再写初稿 |
| 场景扩展技能 | ✅ | 按关键词追加：数据分析、研究简报、剧本、视频提示词、代码评审、安全审查、测试计划、会议纪要 |
| Guizang HTML PPT | ✅ | 内嵌 `op7418/guizang-ppt-skill`（AGPL-3.0）；`format=html` / “网页 PPT / 归藏 / 瑞士风”时生成单文件 HTML 幻灯片 |
| 推理计划 / 蒸馏数据 | ✅/⚠️ | `reasoning_plan` 写入黑板；导出包含计划；`build_distillation_data.py` 生成 teacher plan JSONL；训练编排未做 |
| 资料库 RAG | ✅ | 上传解析（md/txt/pdf/docx/xlsx/csv/html/json）→ 切分 → 向量化 → 混合检索（向量 + 关键词）→ 任务引用 |
| 产物交付 | ✅ | 真实 `.pptx` / `.docx` / `.xlsx` / `.zip` / `.md` / `.html`（Guizang），可下载；Office 文件已用库重新打开校验 |
| 任务事件流 | ✅ | 任务级 SSE 实时事件（路由、初稿、评审、修订、产物、完成）；不是逐 token 流 |
| 成本账本 | ✅ | 按档位 / 场景 / Agent / 天聚合；最近调用明细；Mock 模式成本为 0 |
| 最小前端 | ✅ | 对话 / 任务 / 资料库 / 设置；管理区含技能 / 场景 / 画布 / 团队 / 成本；明暗主题；响应式 |
| Apple-inspired UI | ✅ | 系统字体、浅灰画布、毛玻璃侧栏、白色圆角卡片、蓝色主操作、iMessage 式对话气泡、暗色模式；`apple.css` 覆盖层 |
| 长期记忆 API | ✅ | `/api/memory` 偏好读写；任务提示词自动带入；按成员隔离 |
| 个人对话 | ✅ | 默认入口；多会话、历史消息、直接对话、资料库检索、交给团队 |
| 对话工具调用 | ✅ | 模型输出 JSON 工具调用；支持 office_generate / web_search / workspace_*；最多 4 步；工具失败回传给模型 |
| PPT 配图 | ✅ | 图片搜索 / 网页抓图 / 下载 / 压缩 / 插入；支持本地图片、URL、搜索词、网页地址；PPTX 与 Guizang HTML 都支持 |
| 对话生成 Office | ✅ | 直接调用 docx / pptx / xlsx 技能，产物存 `chat_artifacts`，下载链接写入回答 |
| 联网搜索 | ✅ | Bing HTML 搜索 + 抓取结果页正文；可开关；结果注入上下文并在末尾列出来源 |
| 工作区读写 | ✅ | 设置工作区根目录；列目录 / 读 / 写 UTF-8 文本；路径越界与 `.env` / `.git` / `.ssh` 拦截 |
| Markdown 渲染 | ✅ | 前端渲染粗体、列表、链接、代码块；提示词约束少用 `**` 和 `-` |
| 个人设定 | ✅ | Agent 名称、人设、回答风格、默认场景、长期记忆；按成员保存 |
| 模型连接设置 | ✅ | 设置页配置 base_url/API Key/MAIN/AUX/TOOL 模型、自动/演示/真实模式；测试连接；写入 `.env` |
| 团队模式 | ✅ | API Key 成员、任务/资料/偏好/成本隔离、管理员视图、每日 token 配额 |
| 任务反馈 | ✅ | 任务详情「已采纳 / 需修改 + 评分 + 评论」；进入 `task_feedback` 与总览统计 |
| 评测集 | ✅ | `eval/dataset.json` + `scripts/evaluate.py`；成功率、产物命中、关键词命中、质量分、token/成本 |
| Docker / K8s 清单 | ⚠️ | `Dockerfile`、`docker-compose.yml`、`deploy/k8s/all-in-one.yaml` 已提供；本机无 Docker，未做容器实测 |
| 用户上传 Skill | ⚠️ | 上传/校验/注册接口已实现，但默认关闭执行；子进程 + 审计钩子沙箱（非容器） |
| SSO / RBAC | ⏳ | 当前是 API Key 团队模式；OIDC/LDAP/企业微信、细粒度角色尚未实现 |
| 多租户 | ⏳ | 按成员隔离；团队/部门级共享空间尚未实现 |
| 思维链蒸馏流水线（方案第十四章） | ✅/⚠️ | 场景规划 + 通用推理规划产出可审计 `reasoning_plan`；teacher plan 数据脚本已提供；训练编排尚未实现 |

**已验证**

- 89 个后端测试通过（`python -m pytest -q`）。
- 场景规划测试：5 个规划技能注册、office 任务写入 `reasoning_plan`、`reasoning.plan` 事件、`skills_used` 包含规划技能；`signature` 包含 big_idea / wow_moment / anti_patterns。
- 扩展技能测试：8 个扩展技能注册；办公数据/研究、AIGC 剧本/提示词、Coding 评审/安全/测试、通用会议纪要按关键词触发并生成额外产物。
- Guizang PPT 测试：`guizang_ppt` 注册、`format=html` 任务生成单文件 HTML、杂志/瑞士两套模板、无 `[必填]` 占位符；真实模型网页 PPT 任务已成功生成并下载。
- 蒸馏脚本在演示模式验证通过：生成 2 条 teacher plan 记录（临时输出已清理）。
- 对话工具测试：Office 文件生成与下载、联网搜索与网页正文抓取、搜索结果注入、工作区读写、路径越界/敏感文件拦截。
- 图片测试：本地图片插入 PPTX、Guizang HTML 内嵌 data URI、`normalize_sections` 保留 image 字段、网页图片候选解析与 page 解析；真实模型 PPTX 与 Guizang HTML 各生成 3 张图片。
- 网页抓图测试：真实抓取 `https://www.w3schools.com/html/html_images.asp`，解析 `og:image`/`img`/`srcset` 并成功下载、压缩、插入。
- 品牌测试：`/api/config` 返回 `Zode-Agent`，`/static/logo.svg`、`/favicon.svg` 可访问，默认 profile 名称为 `Zode-Agent`。
- 真实模型工具链验证：DeepSeek-V4.1-Flash 下完成 JSON 工具循环；实际生成 `.pptx`、联网搜索并抓取天气页正文、读取并改写工作区文件。
- 真实模型规划验证：office 任务产出 `reasoning_plan`（含 approaches / risks / verification / section_plan / signature），并成功生成 `.pptx`；`signature` 包含 big_idea、wow_moment、visual_metaphor、specific_details、anti_patterns、acceptance。
- 真实模型扩展验证：office 数据/研究任务额外生成数据分析工作簿和研究简报；Coding 真实任务在本次验证中出现 provider 空响应/超时，Mock 与单测通过。
- Apple-inspired UI：桌面/移动/暗色截图、console 0 error、无横向溢出；计算样式与对比度审计通过。
- 个人对话测试：会话创建、历史消息、Mock 回复、成员隔离。
- 个人设定 / 模型设置测试：人设读写、默认场景校验、模型配置读取、演示模式测试。
- 团队模式测试：成员隔离、管理员权限、Key 轮换/停用、每日配额。
- 自定义场景测试：新增/编辑/删除、内置场景保护、用自定义场景跑完整任务。
- 画布布局测试：默认布局、保存、按成员隔离；前端布局 JSON 保存/恢复默认已验证。
- 反馈、评测、审计钩子沙箱均有测试覆盖。
- 评测脚本在 Mock 模式跑通 8 个任务：成功率 1.0、产物命中 1.0、关键词命中 1.0、平均质量 8.63；结果见 `eval/results/20261222-021031.json`。
- 真实运行环境截图：1440 桌面与 390 移动端；浏览器控制台 0 error；无横向溢出。
- 端到端：创建任务 → 路由 → 初稿 → 2 位评审 → 修订 → 技能生成 → 下载产物。
- 生成文件校验：`.pptx` 可被 `python-pptx` 打开、`.docx` 可被 `python-docx` 打开、`.xlsx` 可被 `openpyxl` 打开、代码 zip 可解压。

---

## 二、快速开始

### 1. 环境

- Python 3.11+（本机验证 3.13）
- 运行时不需要 Node.js；前端是零构建的原生 JS/CSS
- Windows / Linux / macOS 均可

### 2. 安装与启动

```powershell
cd E:\dshwork\agent-platform
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

打开 <http://127.0.0.1:8010>，默认进入「对话」页。第一次使用建议先点左侧「设置」：

- 在「Zode-Agent」里设置名称、人设、回答风格、默认场景和长期记忆；
- 在「模型连接」里填入 Base URL、API Key、MAIN/AUX/TOOL 模型，保存并测试连接；
- 没有配置模型时会进入**演示模式**（Mock），对话里会明确标注；不会自动塞示例任务。

也可以直接使用读取 `.env` 中 `AGENT_HOST` / `AGENT_PORT` 的入口：

```powershell
python run.py
```

或者使用脚本：

```powershell
.\scripts\run.ps1
```

```bash
./scripts/run.sh
```

没有配置任何模型 Key 时，服务自动进入**演示模式**（Mock）：路由、评审、修订、技能、产物全部可跑，输出是确定性的示例内容，用于验证流程与界面。

### 3. 灌入演示数据（可选）

```powershell
python scripts\seed_demo.py --base-url http://127.0.0.1:8010
```

会做这些事：

1. 上传 `examples/2026_新能源汽车出海市场简报.md` 到资料库；
2. 创建一个自定义「营销场景」；
3. 创建 6 个任务：PPT、Word、AIGC 分镜、Coding、通用分析，以及用自定义营销场景跑的一个 PPT；
4. 把任务 ID 写入 `data/seed.json`，供截图脚本使用。

如果已开启团队模式，追加 `--token <成员或管理员 API Key>`；否则脚本会得到 401。自定义场景需要管理员令牌。

### 4. 接入真实模型

**推荐：在「设置 → 模型连接」里填写** Base URL、API Key、MAIN/AUX/TOOL 模型，保存后点「测试连接」。保存会写入项目根目录的 `.env`，并立即热加载，不需要重启。

也可以手动复制 `.env.example` 为 `.env`。以 DeepSeek 为例：

```env
AGENT_DEMO_MODE=auto
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=sk-xxxxxxxx
LLM_MODEL_MAIN=deepseek-chat
LLM_MODEL_AUX=deepseek-chat
LLM_MODEL_TOOL=deepseek-chat
```

重启服务即可。`AGENT_DEMO_MODE=auto` 会在检测到 `LLM_BASE_URL + LLM_MODEL_MAIN` 时切换为真实模型；也可以强制 `true` / `false`。

模型分档、单价、降级模型、超时、重试等都在 `.env.example` 中有注释。价格单位是**人民币 / 每百万 token**，仅用于本地估算。

### 5. 测试

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

UI 截图与基础布局审计（先运行一次 `seed_demo.py`，生成演示任务与 `data/seed.json`）：

```powershell
python scripts\screenshot.py --base-url http://127.0.0.1:8010
```

团队模式下追加 `--token <API Key>`。脚本使用本机 Chrome/Edge 和 Playwright；不下载额外浏览器。

---

### 6. 团队模式

默认仍是本地单用户模式（打开即用）。要切换到团队模式，打开左侧「团队」，创建第一个成员；在没有 `AGENT_API_TOKEN` 时，第一个成员会自动成为管理员，当前浏览器会自动用该成员的 API Key 登录。**请保存页面显示的 API Key，它只显示一次。**

也可以用 CLI：

```powershell
python scripts/create_user.py --name "管理员" --role admin --quota 100000
```

- 每个成员一个 API Key；任务、资料库、偏好、成本按成员隔离；管理员能看到全部。
- 每日 token 配额：`0` 表示不限；创建任务时预检查，Gateway 每次调用前再检查。
- 团队页支持创建、停用/启用、轮换 Key、删除；也可直接调用 `/api/users`。
- 单用户模式下已存在的任务 `owner_id` 为空，管理员可见；切换到团队模式后，成员只看到自己的新任务。

### 7. 评测

```powershell
python scripts\evaluate.py --base-url http://127.0.0.1:8010
```

- 数据集在 `eval/dataset.json`，当前 8 个任务，覆盖办公 / AIGC / Coding / 通用。
- 输出每个任务的：状态、产物是否命中、质量分、关键词命中率、token、成本、耗时。
- 结果写入 `eval/results/<timestamp>.json`，包含 summary 与按场景拆分。
- 修改 Prompt / 换模型 / 调评审轮次后跑一遍，比「凭感觉调优」可靠。
- 训练数据原始导出：`python scripts/export_training_data.py --out eval/training-data.jsonl`；包含任务、终稿、评审、反馈、`reasoning_plan`，供后续清洗/蒸馏流水线使用（不是可直接训练的 SFT 文件）。

### 8. Docker / K8s

```powershell
copy .env.example .env
docker compose up --build
```

或参考 `deploy/k8s/all-in-one.yaml` 与 `deploy/k8s/README.md`。当前清单是**单副本**，因为 SQLite + 进程内线程池 + 本地文件不适合多实例；多副本前先切 PostgreSQL、外部队列和对象存储。本机没有 Docker，容器清单未做实际运行验证。

### 9. 自定义场景

打开「场景」页，管理员可以新增、编辑、删除自定义场景：

- 场景 ID、名称、标签、描述、示例；
- 主笔名称 / 档位 / 人设；
- 评审团队（1~4 位，各自关注点）；
- 技能（多选）；
- 输出契约：通用 / 办公 / AIGC / Coding；
- 短任务跳过评审阈值。

保存后立即出现在任务页场景筛选、对话里的「交给团队」场景选项和场景页里。内置场景只读；自定义场景可以删除。输出契约决定主笔的 JSON 契约与默认技能；自定义场景显式勾选的技能会被强制纳入选择。

### 10. 画布（Schema 驱动）

左侧「画布」是一个可配置工作台。布局是 JSON，内容由前端组件注册表渲染：

```json
{
  "columns": 12,
  "widgets": [
    {"type": "ledger", "span": 4},
    {"type": "composer", "span": 8},
    {"type": "recent", "span": 8},
    {"type": "usage", "span": 4}
  ]
}
```

可用组件：`ledger`、`composer`、`recent`、`usage`、`knowledge`、`team`、`skills`、`scenes`、`feedback`。每个成员保存自己的布局（`memories` 里的 `layout:canvas`），可一键恢复默认；未知组件会显示占位，不会让页面崩。对话页/任务页仍保留手工布局，画布是 Phase 4 的 Schema 驱动增量。

### 11. 个人对话与设定

- 默认入口是「对话」：左侧会话列表，右侧消息流，底部输入框；`Enter` 发送、`Shift+Enter` 换行。
- 「设置」里配置 Agent 名称、人设、回答风格、默认场景、长期记忆、工作区根目录；这些会进入对话的系统提示词。
- 「模型连接」里配置 Base URL、API Key、MAIN/AUX/TOOL 模型；保存后写 `.env` 并热加载，无需重启。
- 没有配置模型时进入演示模式，对话里会明确标注；不会自动创建示例任务或示例对话。
- 输入框旁有「联网」和「工作区」开关：
  - 联网：模型可调用 `web_search`，并抓取最相关结果的网页正文；结果注入上下文，回答末尾列出来源；
  - 工作区：模型可在设置的工作区根目录内 `list / read / write` UTF-8 文本，写前会先读；`.env` / `.git` / `.ssh` 被拦截；
  - 文件：模型可调用 `office_generate` 直接生成 `.docx` / `.pptx` / `.xlsx`，回答里给出下载链接。
- 「交给团队」会把当前输入（或最后一条用户消息）作为任务交给多 Agent 流程，进入任务详情。
- 对话会检索当前成员的资料库，并把相关片段作为参考注入系统提示词。

### 12. Apple-inspired UI

当前界面是 Apple 设计语言启发的「Quiet Precision」主题：

- 系统字体栈（SF Pro / `-apple-system` / Segoe UI 回退），等宽标签用 SF Mono / Cascadia；
- `#f5f5f7` 浅灰画布、白色 20~24px 圆角卡片、1px 细边 + 两层柔和阴影；
- 左侧毛玻璃侧栏、当前导航白色胶囊、蓝色主操作（`#0066cc`，悬停 `#0071e3`）；
- 对话页为 iMessage 式气泡：用户蓝色、助手浅灰；输入框浅灰圆角，发送按钮胶囊；
- 页面主标题收敛为「任务 / 技能 / 资料库 / 设置 / 团队 / 场景 / 画布 / 成本」，不再使用营销式大标题；
- 暗色模式：纯黑画布、`#1c1c1e` 表面、`#2c2c2e` 输入框、系统蓝；
- 样式在 `app/static/apple.css` 中覆盖 `styles.css`；不复制 Apple 的图标、字体文件或界面素材。

### 13. 场景规划与蒸馏

在写初稿之前，编排器会先让规划技能产出一份**可审计的结构化计划**，写入黑板 `reasoning_plan`，再交给主笔：

- `office_planner`：PPT / Word / Excel 的受众、结论、证据、结构与质量门禁；
- `aigc_planner`：短剧/漫剧的钩子、人物动机、分镜、连续性与视觉提示词；
- `coding_planner`：需求/验收、接口、测试、安全、文件结构与交付；
- `reasoning_planner`：跨场景的拆解、候选方案比较、假设/风险/自检；
- `signature_planner`：把 GPT-6.3 Astra 公开提示词模式转化为“惊艳质量”规划：一句话承诺、记忆点、视觉/结构隐喻、具体细节、反模式和验收。

公开方法参考 Plan-and-Solve、ReAct、Self-Consistency、Reflexion、Tree of Thoughts，以及 `dair-ai/Prompt-Engineering-Guide`；GPT-6.3 Astra 的公开提示词研究见 [GPT6_PROMPT_RESEARCH.md](docs/GPT6_PROMPT_RESEARCH.md)。仓库、星数和许可见 [SKILL_SOURCES.md](docs/SKILL_SOURCES.md)。**不抓取闭源模型的私有思维链**，只做结构化、可审计的推理计划。

生成蒸馏数据：

```powershell
python scripts\export_training_data.py --out eval\training-data.jsonl
python scripts\build_distillation_data.py --limit 8 --out eval\distillation\teacher-plans.jsonl
```

- 第一条导出任务终稿、评审、反馈、`reasoning_plan`；
- 第二条用配置的 MAIN 模型作为 teacher，按场景规划技能生成 chat 风格 JSONL；
- 训练（LoRA / DPO）不在仓库内，数据格式和边界见 [DISTILLATION.md](docs/DISTILLATION.md)。

### 14. Guizang HTML 幻灯片

PPT 模块现在除了 `.pptx`，还支持 Guizang 的网页 PPT：

- 上游：`third_party/guizang-ppt-skill/`（`op7418/guizang-ppt-skill`，AGPL-3.0，作者歸藏）。
- 任务 `format=html`，或 prompt 里出现“网页 PPT / HTML 幻灯片 / Guizang / 归藏 / 瑞士风”时，自动选择 `guizang_ppt`。
- 默认生成风格 A（电子杂志 × 电子墨水）；prompt 含“瑞士 / Swiss / 国际主义”时生成风格 B（瑞士国际主义）。
- 输出单文件 `.html`，保留上游的翻页、演讲者模式、备注、主题和动效；可直接在浏览器打开。
- 对话里也可以说“用归藏风格做一份网页 PPT”，聊天工具会调用 `office_generate(kind="html")`。
- 由于上游是 AGPL-3.0，本项目整体按 AGPL-3.0 分发，见 `LICENSE` 和 `THIRD_PARTY_NOTICES.md`。

### 15. PPT 配图

PPTX 和 Guizang HTML 都支持图片：

- **搜索词**：section 里写 `"image": {"query": "AI 个人助手 产品界面", "caption": "示意图"}`；生成时用 Bing Images 搜索、下载、压缩后插入。
- **直接 URL**：`"image": {"url": "https://.../x.jpg", "caption": "..."}`。
- **本地图片**：`"image": {"path": "assets/cover.jpg", "caption": "..."}`，相对工作区根目录；也支持对话工作区。
- **网页抓图**：`"image": {"page": "https://example.com/article", "caption": "..."}`；会解析网页的 `og:image`、`img`、`srcset`，下载、校验、压缩后插入。
- 任务 prompt 里说“需要配图 / 带图片 / 图文并茂”，模型会在相关 section 输出 image 查询；如果用户给了网页链接并说“从这个网页抓图”，模型会填 `image.page`。没有合适图片时宁可不放。
- 图片会转成 JPEG、限制到 1600px 以内；下载上限 8MB；只允许公网 HTTP/HTTPS，阻止内网地址。
- 图片搜索复用 `AGENT_WEB_SEARCH_ENABLED`；关闭联网后仍可用本地图片或直接 URL。
- 当前不支持 AI 生成图片；需要接图像生成 API 时可以再加。

> 联网图片来自公开搜索结果，正式对外发布前请确认版权/授权；本项目不声明这些图片的商用权利。

## 三、与方案的对应关系

| 方案章节 | MVP 落地 |
|---|---|
| 二、LLM 接入层 | `app/core/gateway.py`：统一网关、三档模型、重试/降级、计量、预算；`app/core/mock_llm.py`：离线 Mock |
| 三、场景路由与专家 Agent | `app/core/router.py`、`app/core/routing_rules.py`、`config/agents.yaml`、`app/core/agents.py` |
| 四、多 Agent 协作与成本 | `app/core/orchestrator.py`：主笔 + 2 评审 + 最多 2 轮；`app/core/blackboard.py`；评审只看初稿；结构化 JSON；简单任务跳过评审 |
| 五、Skill 与资料库 | `app/skills/registry.py`、`app/skills/builtin/*`、`app/rag/*`；SKILL.md 动态匹配；RAG 混合检索 |
| 六、团队协作与上下文 | 任务上下文（SQLite 黑板）、会话（任务事件）、长期偏好（`memories` 表）三层；API Key 团队模式按成员隔离任务/资料/偏好/成本；尚未做多人实时协作 |
| 七、可定制前端 | 组件化视图（对话/任务/技能/资料库/成本/团队/场景/画布）、主题变量、响应式、任务反馈、自定义场景/专家编辑器、Schema 驱动画布；尚未做完整 JSON Schema 布局重构与组件市场 |
| 八、技术选型 | 见下方「取舍」；接口封装在 Gateway / Orchestrator / SkillRegistry / KnowledgeBase 之后 |
| 九、实施路线图 | 见 `docs/ROADMAP.md`；Phase 1/2 完成，Phase 3 基本完成，Phase 4 部分完成；团队模式、反馈、评测、自定义场景与部署清单已补 |
| 十三、部署形态 | 同一套 B/S 结构；本地演示用 SQLite；`Dockerfile` / `docker-compose.yml` / K8s 单副本清单；内网化路径见 `docs/SECURITY.md` |
| 十四、思维链蒸馏 | 场景规划技能产出 `reasoning_plan`；`scripts/export_training_data.py` 导出任务/评审/反馈/计划；`scripts/build_distillation_data.py` 生成 teacher plan JSONL；训练编排未实现 |

---

## 四、目录结构

```text
agent-platform/
├── app/
│   ├── main.py                 # FastAPI 应用与生命周期
│   ├── config.py               # 环境配置（.env 读取）
│   ├── database.py             # SQLite / SQLAlchemy
│   ├── models.py               # 任务、用户、对话、对话文件、自定义场景、反馈、事件、黑板、评审、产物、用量、技能、RAG、记忆
│   ├── schemas.py              # API 模型
│   ├── api/                    # 路由：system / tasks / chat / profile / settings / skills / knowledge / usage / users / scenes / layouts
│   ├── core/
│   │   ├── gateway.py          # 统一 LLM Gateway
│   │   ├── mock_llm.py         # 离线确定性 Mock
│   │   ├── router.py           # 场景路由
│   │   ├── orchestrator.py     # 主从评审状态机
│   │   ├── blackboard.py       # 共享黑板
│   │   ├── prompts.py          # 提示词与 JSON 契约
│   │   ├── quota.py            # 每日 token 配额
│   │   ├── web.py              # Bing HTML 搜索
│   │   ├── images.py           # 图片搜索/下载/压缩/解析
│   │   ├── workspace.py        # 工作区安全读写
│   │   ├── envfile.py          # 设置页写 .env
│   │   └── security.py         # 文件名、路径、zip、API Key 哈希、用户技能扫描
│   ├── skills/
│   │   ├── registry.py         # 扫描 / 匹配 / 执行
│   │   ├── runner.py           # 用户技能子进程执行
│   │   ├── _sandbox_entry.py   # 子进程审计钩子沙箱
│   │   └── builtin/            # 7 个交付技能 + 5 个规划技能 + 8 个扩展技能
│   ├── rag/                    # 解析、切分、向量、混合检索
│   ├── services/               # 运行时单例、任务队列、统计、用户、评测、对话 Agent、对话工具
│   └── static/                 # index.html / styles.css / apple.css / app.js / favicon
├── config/agents.yaml          # 场景、主笔、评审、技能声明
├── third_party/                # Guizang PPT Skill（AGPL-3.0，直接内嵌）
├── scripts/                    # 启动、种子、截图、评测、创建用户、数据导出、蒸馏数据
├── eval/                       # 评测数据集与结果
├── deploy/k8s/                 # K8s 单副本清单
├── tests/                      # 89 个测试
├── docs/                       # 架构、设计、安全、部署、路线图、技能来源、蒸馏
├── examples/                   # 示例资料
├── screenshots/                # 真实运行截图
├── Dockerfile / docker-compose.yml
├── run.py                      # 读取 .env 的本地入口
└── data/                       # 运行时数据（SQLite、产物、资料、用户技能）
```

---

## 五、核心设计

### 1. 一次任务的链路

```text
用户输入
  → 场景路由（手动 / 规则 / TOOL 小模型）
  → 资料库检索（最多 3 段，带编号）
  → 技能动态匹配（只注入 top-k）
  → 主笔（MAIN）写初稿 → 黑板 draft_v1
  → 两位评审（AUX）并行、只看初稿 → 结构化评分与问题
  → 未达标且未超轮次：主笔按意见修订 → draft_vN
  → 终稿 → 技能生成文件 → 产物归档
  → 用量汇总 → 成本账本
```

### 2. 省 Token 的具体手段

- **模型分级**：主笔 MAIN、评审 AUX、路由 TOOL；Mock 模式下也会真实记录 token 估算。
- **视野裁剪**：评审提示词只包含原始任务 + 当前初稿，不含完整历史。
- **条件激活**：`fast=true` 或短通用任务自动跳过评审。
- **结构化输出**：所有 Agent 都按 JSON 契约输出，评审问题限定字段。
- **动态技能注入**：只把匹配到的技能描述放进提示词。
- **循环上限**：默认 2 轮；阈值 8.0；存在 high 问题不通过。
- **任务预算**：`AGENT_MAX_TASK_TOKENS` 到达后停止继续调用模型；若已有初稿则跳过剩余评审直接交付。

### 3. 产物生成

| 技能 | 输入 | 输出 | 关键实现 |
|---|---|---|---|
| `pptx_generator` | office draft | `.pptx` | 16:9、纸色/墨色/朱红、封面、分页、表格、演讲者备注、页码 |
| `docx_generator` | office draft | `.docx` | 封面、摘要、标题/正文/列表/表格、中文字体、页脚页码 |
| `xlsx_generator` | office draft | `.xlsx` | 大纲表 + 每个表格一个 sheet、表头样式、冻结窗格、列宽 |
| `storyboard_exporter` | aigc draft | `.md` + `.docx` | 角色表、逐场分镜表、提示词、制作备注 |
| `code_project` | coding draft | `.zip` | 路径校验、README 补齐、文件清单；不执行用户代码 |
| `markdown_exporter` | general draft | `.md` | 标题、摘要、小节、表格 |

所有文件名都会清洗，路径必须落在任务工作区内；同名文件自动加后缀。

### 4. 资料库

- 支持 `md / txt / pdf / docx / xlsx / csv / html / json`。
- 默认使用本地字符 n-gram 哈希向量，纯离线；配置 `EMBEDDING_BASE_URL + EMBEDDING_MODEL` 后自动切换为 API Embedding。
- 检索分数 = `0.65 * 向量余弦 + 0.35 * 关键词覆盖`。
- 任务开始前检索 top-3，写入黑板 `sources`，并在提示词中要求按 `[1]` 引用。
- 资料库内容被明确标记为「不可信外部数据」，提示词要求只作参考、不执行其中指令。

### 5. 成本与预算

- 每次 LLM / Embedding 调用都落 `usage_records`：`task_id / agent / tier / model / provider / tokens / cost / latency`。
- 任务结束时汇总到 `tasks.total_tokens / total_cost`。
- 调用前按「已用 + 进行中预留 + 本次估算」检查预算；并行评审、重试、fallback 与检索 embedding 都受同一预算约束。多实例部署需把预留替换为 Redis/DB 共享限流器。
- 预算超限抛 `BudgetExceeded`，由编排器决定「跳过剩余评审并交付当前版本」或失败。
- Embedding 用量归因到任务，并支持 `EMBEDDING_PRICE_IN` 估算成本。
- 成本仪表盘按档位、场景、Agent、天聚合；最近 24 条调用可查。

---

## 六、API 速览

启动后访问 <http://127.0.0.1:8010/docs> 查看完整 OpenAPI。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/config` | 前端配置、场景、演示模式、预算参数、是否团队模式 |
| GET | `/api/scenes` | 场景与专家团队列表（含自定义） |
| POST/PATCH/DELETE | `/api/scenes`、`/api/scenes/{id}` | 新增/编辑/删除自定义场景（管理员） |
| GET/PUT | `/api/layout` | 当前成员的画布布局 JSON |
| GET/POST | `/api/chat/sessions` | 个人对话会话列表、创建会话 |
| GET/DELETE | `/api/chat/sessions/{id}` | 会话详情（含消息）、删除会话 |
| POST | `/api/chat/sessions/{id}/messages` | 发送消息；可带 `web_search` / `workspace` 开关；返回用户/助手消息 |
| GET | `/api/chat/artifacts/{id}/download` | 下载对话中生成的 Office 文件 |
| GET/PUT | `/api/profile` | Zode-Agent 名称、人设、风格、默认场景、长期记忆、工作区根目录 |
| GET/PUT | `/api/settings/model` | 模型连接配置（管理员）；不回传 API Key |
| POST | `/api/settings/model/test` | 测试模型连接（管理员） |
| GET | `/api/me` | 当前成员/令牌身份、角色、配额 |
| GET | `/api/dashboard` | 总览账本与最近任务 |
| POST | `/api/tasks` | 创建任务 `{prompt, scene, params}` |
| GET | `/api/tasks` | 任务列表（`status/scene/q/limit/offset`） |
| GET | `/api/tasks/{id}` | 任务详情（事件、黑板、评审、产物、用量、终稿） |
| GET | `/api/tasks/{id}/events` | SSE 事件流（支持 `after` / `Last-Event-ID`） |
| GET | `/api/tasks/{id}/events/list` | 事件列表 |
| POST | `/api/tasks/{id}/cancel` | 请求取消 |
| POST | `/api/tasks/{id}/retry` | 创建重试任务 |
| DELETE | `/api/tasks/{id}` | 删除终态任务及产物 |
| POST/GET | `/api/tasks/{id}/feedback` | 提交/查看任务反馈 |
| GET | `/api/tasks/{id}/artifacts/{aid}/download` | 下载产物 |
| GET/POST | `/api/users` | 成员列表、创建成员（管理员） |
| PATCH/DELETE | `/api/users/{id}` | 停用/启用/调整配额、删除成员（管理员） |
| POST | `/api/users/{id}/rotate-key` | 轮换成员 API Key（管理员） |
| GET/PATCH | `/api/skills`、`/api/skills/{id}` | 技能列表、启停 |
| POST | `/api/skills/upload` | 上传用户技能（默认 403） |
| GET/POST | `/api/knowledge`、`/api/knowledge/upload` | 资料列表、上传 |
| POST | `/api/knowledge/search` | 混合检索 |
| DELETE | `/api/knowledge/{id}` | 删除资料 |
| GET | `/api/usage/summary` | 成本汇总（`days` 控制每日走势窗口；累计统计为全部记录） |
| GET/PUT/DELETE | `/api/memory` | 长期偏好 |

任务创建参数：

```json
{
  "prompt": "做一份关于新能源汽车出海的 10 页 PPT",
  "scene": "auto",
  "params": {
    "review": true,
    "fast": false,
    "format": "pptx",
    "max_review_rounds": 2,
    "brand_color": "#C8452D",
    "audience": "海外经销商",
    "tone": "克制、专业",
    "filename": "main.py"
  }
}
```

- `scene`：`auto` 或任意已注册场景 id（内置 office / aigc / coding / general，或自定义场景）
- `params.review`：是否启用评审闭环（默认取服务端配置）
- `params.fast`：快速模式，直接跳过评审
- `params.format`：办公场景强制 `pptx / docx / xlsx`
- `params.filename`：可选文件名提示，用于按后缀路由（如 `main.py`、`报告.docx`）
- `params.max_review_rounds`：覆盖全局最大轮次

---

## 七、安全边界与已知限制

**默认是单用户本地模式；创建第一个成员后切换为 API Key 团队模式。它不是完整的 SSO/多租户生产平台。**

- 默认打开是个人对话；需要多 Agent 时点「交给团队」。模型配置在「设置」里写入 `.env` 并热加载；生产建议改用 Secret Manager。
- 模型本身不需要原生支持 Office、联网或文件系统：这些由本地工具层提供（`office_generate` / `web_search` / `workspace_*`）。工具调用最多 4 步，模型不保证每次都正确调用；失败会回传给模型。
- 联网搜索使用 Bing HTML，并抓取前 2 个结果页正文；可能受网络、地区或反爬影响；需要更稳定的搜索可替换为 SearXNG / Serper / Brave API。`web_fetch` 只允许公网 HTTP/HTTPS，拒绝内网/回环地址。
- 工作区只支持 UTF-8 文本，单文件读写上限 1MB；不执行 shell；`.env` / `.git` / `.ssh` 被禁止。工作区根目录由用户在设置里指定，写文件前会先读取原文件。
- 对话生成的 Office 文件由内置技能模板生成；UI 已是 Apple-inspired 主题，但 PPT / DOCX 模板仍使用原来的纸墨配色，后续可统一。
- 真实模型 Coding 任务可能遇到 provider 空响应/超时（重试 3 次仍失败时任务失败）；Mock 与单测通过，建议降低单次输出规模或切换模型后重试。
- 默认无登录；可设置 `AGENT_API_TOKEN`，或创建成员 API Key。支持 `Authorization: Bearer`、`X-API-Key`。为 EventSource 和下载链接保留 `?token=`，但该方式仅对 `/events` 与 `/download` 路径生效，其他接口不接受 query token。
- 团队模式按成员隔离任务、资料、偏好、成本；管理员能看到全部。已有每日 token 配额（创建时预检查 + Gateway 调用前检查）。
- 用户上传 Skill 默认**不可执行**；开启后会在子进程、超时、环境变量裁剪、静态危险模式扫描和审计钩子沙箱下运行（阻断网络/子进程/ctypes，限制读写路径）。这仍**不是容器级安全边界**，生产必须放进无网络、资源限额的容器。
- 用户技能作为扩展技能执行：主产物仍由场景内置技能生成，匹配到的已启用用户技能会追加产物；与内置技能同名的上传会被拒绝。禁用某个内置技能时，交付会回退到同场景其他已启用技能。
- 任务由原子 `queued → running` 领取；取消/删除/重试不会与 Worker 互相覆盖状态。排队中取消只由 API 发一次终态事件，Worker 抢不到领取权会直接退出。
- 上传按 1 MB 分块读取，超过上限立即 413；zip 解压按实际写出字节限制，坏包/加密包/异常压缩比返回 400。
- 任务在进程内线程池执行（2 个 worker）；服务重启会把 queued/running 任务标记为 failed。多实例需要外部队列。
- 预算在进程内做调用前预留，覆盖并行评审与重试；检索 embedding 也计入任务用量。多实例需要共享限流器。
- SQLite 适合单机；多 worker / 多租户请换 PostgreSQL + Redis/Celery 或 Temporal。
- 只有轻量增量迁移（为旧库补 `owner_id` 等列）；没有完整 Alembic 版本管理，升级前请备份 `data/agent.db`。
- 没有 SSO、RBAC、团队/部门级共享空间、审计后台；当前成员隔离是“个人上下文隔离”，管理员可看全部。
- Docker / K8s 清单已提供，但本机无 Docker，未做容器实测。
- 任务事件流是任务级 SSE，不是逐 token 流；前端通过事件刷新状态。
- 没有 PDF / Office 在线预览；产物下载后在本地打开。
- 真实模型的 JSON 稳定性取决于供应商；Gateway 在 JSON 解析失败时会要求一次修复重试，仍失败则按阶段降级（评审跳过 / 修订保留上一版）。
- Mock 输出是固定示例内容，不代表真实模型质量。

更完整的边界与上线检查见 [docs/SECURITY.md](docs/SECURITY.md)。

---

## 八、与方案的取舍

方案建议 **LangGraph + LiteLLM + Chroma + Next.js**。MVP 选择了更轻的组合：

| 方案建议 | MVP 选择 | 原因 | 如何替换 |
|---|---|---|---|
| LangGraph | 自研显式状态机（`Orchestrator`） | 无额外依赖、离线测试快、共享黑板与并行评审更直观 | 状态机接口已隔离；可将 `run()` 内部换成 LangGraph 图 |
| LiteLLM | `httpx` 直连 OpenAI 兼容协议 | 减少重依赖；覆盖 DeepSeek/OpenAI/Qwen/vLLM 等 | 在 `LLMGateway._chat_remote` 后替换为 LiteLLM |
| Chroma | SQLite + numpy 本地哈希向量 | 零服务、可离线；资料量小 | 实现同样的 `search()` 接口即可换 Qdrant/Chroma |
| Next.js + shadcn | 原生 JS/CSS 单页 | 无 Node 构建链，打开即用 | 前端只是 `/api/*` 的消费者，可整体换壳 |
| Docker 沙箱 | 子进程 + 超时 + 静态扫描 | MVP 时间与依赖限制 | 见 `docs/SECURITY.md` 的容器化清单 |

这些取舍都写在接口边界后面：Gateway、Orchestrator、SkillRegistry、KnowledgeBase 的调用方不依赖具体实现。

---

## 九、已验证与截图

| 截图 | 说明 |
|---|---|
| [个人对话](screenshots/01-chat.png) | 默认入口：对话、会话列表、Agent 状态 |
| [任务详情](screenshots/02-task-ppt.png) | 时间线、终稿结构、产物 |
| [评审](screenshots/03-task-reviews.png) | 两轮评审、评分、问题与建议 |
| [黑板](screenshots/04-task-blackboard.png) | 版本化黑板条目 |
| [技能](screenshots/05-skills.png) | 内置技能、启停、上传入口 |
| [资料库](screenshots/06-knowledge.png) | 上传、检索、资料清单 |
| [成本](screenshots/07-usage.png) | Token 走势、档位/场景/Agent 拆分、调用明细 |
| [任务账本](screenshots/08-tasks.png) | 任务列表与筛选 |
| [设置](screenshots/20-settings.png) | Agent 人设、长期记忆、模型连接 |
| [团队](screenshots/14-team.png) | 成员、角色、每日配额、API Key 管理 |
| [场景](screenshots/18-scenes.png) | 内置/自定义场景、主笔、评审、技能与输出契约 |
| [画布](screenshots/19-canvas.png) | Schema 驱动的自定义工作台与布局 JSON |
| [任务反馈](screenshots/17-task-feedback.png) | 已采纳/需修改、评分与评论 |
| [移动端对话](screenshots/09-chat-mobile.png) | 390px 响应式 |
| [移动端任务](screenshots/10-task-mobile.png) | 移动端任务详情 |
| [暗色对话](screenshots/12-chat-dark.png) | 主题系统 |
| [暗色任务](screenshots/13-task-dark.png) | 暗色任务详情 |

> 截图由 `scripts/screenshot.py` 在真实运行环境捕获；脚本同时检查浏览器 console error 与横向溢出。视觉自查基于实际截图、OCR 文本与 DOM 布局审计；没有使用独立视觉模型评分。

---

## 十、后续路线

1. **真正的沙箱**：Docker/K8s Job、无网络、CPU/内存/时长限额、上传技能人工审核。
2. **队列与多租户**：PostgreSQL、Redis/Celery、`tenant_id`、SSO、RBAC、配额。
3. **流式体验**：逐 token 输出、Agent 状态卡实时推送。
4. **前端可定制**：JSON Schema 布局、组件市场、更多自定义场景/专家能力。
5. **评测集**：每场景 10~20 个典型任务，改 Prompt/换模型自动回归。
6. **数据飞轮**：满意度反馈、训练样本沉淀、蒸馏流水线（方案第十四章）。
7. **生产部署**：Docker Compose、对象存储、反向代理、HTTPS、审计日志。

详见 [docs/ROADMAP.md](docs/ROADMAP.md)。

## 文档

- [架构说明](docs/ARCHITECTURE.md)：分层、数据模型、任务生命周期、Gateway、编排、扩展点与 ADR。
- [视觉与交互设计](docs/DESIGN.md)：设计 brief、页面结构、设计 token、响应式与验证记录。
- [安全边界与上线检查](docs/SECURITY.md)：当前边界、已知风险、内网/公网上线清单、沙箱参考形态。
- [部署指南](docs/DEPLOYMENT.md)：本地 / Docker Compose / K8s、团队引导、数据备份、技能沙箱。
- [评测指南](docs/EVALUATION.md)：数据集、指标、运行方式与使用建议。
- [路线图与当前进度](docs/ROADMAP.md)：对照方案 Phase 1~4 与第十四章的完成度。
- [Skill 来源与许可](docs/SKILL_SOURCES.md)：高星仓库、星数、许可证与内嵌方式。
- [场景规划与蒸馏](docs/DISTILLATION.md)：规划技能、teacher plan 数据与训练边界。
- [GPT-6.3 提示词研究](docs/GPT6_PROMPT_RESEARCH.md)：公开资料、惊艳效果模式与内置 Skill 的映射。
- [项目讲解与复现](PROJECT_GUIDE.md)：一份可独立阅读/分享的 Markdown 项目说明与复现指南。
- [项目讲解与复现（详细版）](docs/REPRODUCE.md)：架构讲解、从零重建顺序、全新实例与故障排查。
- [第三方声明](THIRD_PARTY_NOTICES.md)：Guizang PPT Skill 与参考项目的许可说明。
- [品牌与 Logo](docs/BRAND.md)：Zode-Agent 的图形概念、颜色与使用规范。
- 运行后访问 `http://127.0.0.1:8010/docs` 查看 OpenAPI。

---

## 十一、常见问题

**Q：为什么启动后是 Mock，不是真实模型？**  
A：没有检测到 `LLM_BASE_URL + LLM_MODEL_MAIN`。设置 `.env` 后重启；或把 `AGENT_DEMO_MODE=false` 强制真实模式（未配置会报错）。

**Q：评审为什么没有跑？**  
A：可能原因：`params.fast=true`、`params.review=false`、通用场景且提示词短于 60 字、`AGENT_MAX_REVIEW_ROUNDS=0`。任务详情里会有 `review.skipped` 事件说明原因。

**Q：为什么任务失败在「技能执行」？**  
A：查看任务时间线里的 `task.failed` 与 `error`。常见原因是真实模型输出的 JSON 不符合契约、文件路径不合法，或输出目录没有写权限。

**Q：上传技能返回 403？**  
A：默认关闭用户技能执行。设置 `AGENT_ALLOW_USER_SKILLS=true` 后重启；生产环境请先完成容器隔离。

**Q：如何切换成 PostgreSQL / Redis？**  
A：当前数据访问集中在 `app/database.py` 与 `app/services/tasks.py`；把 engine/session 换成 PostgreSQL，把线程池换成 Celery/Temporal 即可，API 与编排逻辑不用改。

---

**License / 使用范围**：本项目内嵌 `op7418/guizang-ppt-skill`（AGPL-3.0），因此整体按 **AGPL-3.0** 分发，详见根目录 `LICENSE` 与 `THIRD_PARTY_NOTICES.md`。若接入公司内部数据，请先按 `docs/SECURITY.md` 做合规与隔离评估。
