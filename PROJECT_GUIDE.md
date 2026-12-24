# Zode-Agent · 项目讲解与复现指南

![Zode-Agent Logo](screenshots/zode-logo.png)

> 一个本地优先的个人 Agent 平台：默认打开就是对话工作台；需要多 Agent 协作时，把任务「交给团队」。
>
> 模型、人设、记忆、工作区和资料库都由你掌控；Office 生成、联网搜索、工作区读写由本地工具层提供。

![个人对话工作台](screenshots/01-chat.png)

---

## 目录

- [1. 项目定位](#1-项目定位)
- [2. 能力清单](#2-能力清单)
- [3. 技术栈](#3-技术栈)
- [4. 架构与目录](#4-架构与目录)
- [5. 核心数据流](#5-核心数据流)
- [6. 复现准备](#6-复现准备)
- [7. 配置 .env](#7-配置-env)
- [8. 启动与首次使用](#8-启动与首次使用)
- [9. 测试、演示数据与团队模式](#9-测试演示数据与团队模式)
- [10. 评测、截图与蒸馏](#10-评测截图与蒸馏)
- [11. 全新实例与从零重建](#11-全新实例与从零重建)
- [12. 验证清单](#12-验证清单)
- [13. 常见问题](#13-常见问题)
- [14. 当前状态与已知限制](#14-当前状态与已知限制)
- [15. 相关文档](#15-相关文档)

---

## 1. 项目定位

**Zode-Agent** 不是一个“展示型 AI 产品页”，而是一个每天能用的个人工作台：

- 打开就是对话，不是营销首页；
- 模型、人设、回答风格、长期记忆、工作区根目录都可以配置；
- 需要 Word / PPT / Excel 时，由本地技能生成真实文件；
- 需要联网时，可以搜索并抓取网页正文；
- 需要改电脑文件时，只能在指定工作区内安全读写；
- 需要多 Agent 协作时，再点「交给团队」，进入主笔 + 评审 + 修订流程；
- 团队模式下有成员 API Key、数据隔离和每日 token 配额。

### 适合谁

- 想把一个 OpenAI 兼容模型变成“自己的 Agent”的个人用户；
- 想研究多 Agent 编排、Skill、RAG、评测和蒸馏数据流程的开发者；
- 想在公司内网部署一个可控 Agent 工作台的小团队。

### 不适合什么

- 不适合直接当多租户 SaaS：当前没有 SSO/RBAC、多副本、外部队列；
- 不适合当无限制的文件/代码执行器：工作区只支持 UTF-8 文本，不执行 shell；
- 不适合逐 token 流式输出：当前是任务级 SSE 事件流。

---

## 2. 能力清单

| 能力 | 状态 | 说明 |
|---|---|---|
| 个人对话 | ✅ | 多会话、历史消息、资料库检索、Markdown 渲染 |
| 对话工具 | ✅ | Office 生成、Bing 联网搜索/网页抓取、工作区读写 |
| 个人设定 | ✅ | 名称、人设、回答风格、默认场景、长期记忆、工作区根目录 |
| 模型连接 | ✅ | Base URL、API Key、MAIN/AUX/TOOL；保存写 `.env` 并热加载 |
| 场景路由 | ✅ | 手动 > 文件后缀/关键词规则 > TOOL 模型分类；支持自定义场景 |
| 多 Agent 编排 | ✅ | 主笔 → 2 位 AUX 评审 → 最多 2 轮修订 → 技能交付 |
| 场景规划 | ✅ | office / aigc / coding / reasoning 四个 planner；先计划再写 |
| Skill 体系 | ✅ | 7 个交付技能 + 5 个规划技能 + 8 个扩展技能；用户技能可上传（默认关闭执行） |
| 资料库 RAG | ✅ | 上传解析 → 切分 → 向量化 → 混合检索 → 任务/对话引用 |
| 产物交付 | ✅ | `.pptx` / `.docx` / `.xlsx` / `.zip` / `.md` / `.html`（Guizang） |
| PPT 配图 | ✅ | 图片搜索 / 网页抓图 / 下载 / 压缩 / 插入；支持本地图片、URL、搜索词、网页地址；PPTX 与 Guizang HTML 都支持 |
| Guizang HTML PPT | ✅ | 内嵌 `op7418/guizang-ppt-skill`（AGPL-3.0）；`format=html` / “网页 PPT / 归藏 / 瑞士风”时生成单文件 HTML 幻灯片 |
| 任务事件 | ✅ | 任务级 SSE；不是逐 token 流 |
| 成本账本 | ✅ | 按档位/场景/Agent/天聚合；最近调用明细 |
| 团队模式 | ✅ | API Key 成员、任务/资料/偏好/成本隔离、每日配额 |
| 任务反馈 | ✅ | 已采纳/需修改 + 评分 + 评论 |
| 自定义场景 | ✅ | UI 可增删改主笔、评审、技能、输出契约 |
| Schema 画布 | ✅ | 布局 JSON + 组件注册表，按成员保存 |
| 评测 | ✅ | 8 个任务、成功率/产物/关键词/质量/token/成本 |
| 蒸馏数据 | ✅/⚠️ | `reasoning_plan` 入黑板；teacher plan 脚本；训练未做 |
| SSO / RBAC | ⏳ | 当前是 API Key 团队模式 |
| 容器级沙箱 | ⚠️ | 子进程 + 审计钩子，不是容器 |
| Docker / K8s | ⚠️ | 清单已提供；本机无 Docker，未实测 |

---

## 3. 技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python 3.11+（本机 3.13.6）、FastAPI、SQLAlchemy 2.x、SQLite WAL |
| 模型 | OpenAI 兼容协议；MAIN / AUX / TOOL 三档；Mock 可离线 |
| 前端 | 原生 HTML / CSS / JS，零构建；Apple-inspired 主题；明暗主题 |
| RAG | 本地字符 n-gram 哈希向量 + 关键词混合检索；可接远程 Embedding |
| Office | python-pptx、python-docx、openpyxl |
| 解析 | pypdf、BeautifulSoup、python-docx、openpyxl |
| 测试 | pytest、Playwright（截图） |
| 部署 | Dockerfile、docker-compose、K8s 单副本参考清单 |

运行时不需要 Node.js。

---

## 4. 架构与目录

### 4.1 分层

```text
┌──────────────────────────────────────────────────────────────┐
│ L5 前端（app/static）                                        │
│ 原生 JS SPA：对话 / 任务 / 技能 / 资料库 / 成本 / 设置       │
│ 通过 /api/* 与 SSE 消费数据；主题变量 + 响应式布局           │
├──────────────────────────────────────────────────────────────┤
│ L4 编排（app/core/orchestrator.py）                          │
│ 路由 → 检索 → 技能匹配 → 规划 → 主笔 → 评审 → 修订 → 交付    │
│ 共享黑板 + 任务事件                                          │
├──────────────────────────────────────────────────────────────┤
│ L3 Agent（config/agents.yaml + prompts.py）                  │
│ 办公主笔 / 短剧主创 / 编程主笔 / 通用助理 + 各 2 位评审      │
├──────────────────────────────────────────────────────────────┤
│ L2 能力（skills/ + rag/ + core/web.py + core/images.py + core/workspace.py）  │
│ SKILL.md 注册中心、动态匹配、内置技能、用户技能、RAG、工具   │
├──────────────────────────────────────────────────────────────┤
│ L1 模型（core/gateway.py + mock_llm.py）                     │
│ MAIN / AUX / TOOL 三档、重试/降级、计量、预算；Mock 可离线   │
└──────────────────────────────────────────────────────────────┘
```

### 4.2 目录

```text
agent-platform/
├── app/
│   ├── main.py                 # FastAPI 应用、生命周期、路由、CSP
│   ├── config.py               # .env 读取、Settings、模型档位
│   ├── database.py             # SQLite + SQLAlchemy、WAL、init_db
│   ├── models.py               # 任务/用户/对话/产物/用量/技能/资料/记忆等表
│   ├── schemas.py              # Pydantic API 模型
│   ├── api/
│   │   ├── tasks.py            # 任务 CRUD、取消、重试、反馈、下载、SSE
│   │   ├── chat.py             # 对话会话、消息、对话产物下载
│   │   ├── profile.py          # Agent 名称/人设/记忆/工作区
│   │   ├── settings.py         # 模型连接配置
│   │   ├── skills.py           # 技能列表、启停、上传
│   │   ├── knowledge.py        # 资料上传、检索、删除
│   │   ├── usage.py            # 成本汇总
│   │   ├── users.py            # 团队成员与 API Key
│   │   ├── scenes.py           # 自定义场景
│   │   ├── layouts.py          # 画布布局
│   │   └── system.py           # health/config/me/dashboard/memory
│   ├── core/
│   │   ├── gateway.py          # LLM Gateway、重试、降级、预算、计量
│   │   ├── mock_llm.py         # 离线 Mock
│   │   ├── router.py           # 手动/规则/模型三级路由
│   │   ├── agents.py           # 读取 agents.yaml + 自定义场景
│   │   ├── prompts.py          # 路由/规划/草稿/评审/修复提示词
│   │   ├── orchestrator.py     # 主从评审状态机、规划、技能交付
│   │   ├── blackboard.py       # 版本化共享黑板
│   │   ├── events.py           # 任务事件
│   │   ├── web.py              # Bing 搜索、查询归一化、公网抓取
│   │   ├── images.py           # 图片搜索、下载、压缩、解析
│   │   ├── workspace.py        # 工作区安全文本读写
│   │   ├── security.py         # 文件名/路径/zip/技能扫描/Key 哈希
│   │   ├── envfile.py          # 设置页写 .env
│   │   └── quota.py            # 每日 token 配额
│   ├── skills/
│   │   ├── registry.py         # 扫描 SKILL.md、匹配、执行
│   │   ├── runner.py           # 用户技能子进程
│   │   ├── _sandbox_entry.py   # 子进程审计钩子
│   │   └── builtin/            # 7 交付技能 + 5 规划技能 + 8 扩展技能
│   ├── rag/                    # 解析、切分、向量、混合检索
│   ├── services/
│   │   ├── runtime.py          # Gateway / Registry / Knowledge 单例
│   │   ├── tasks.py            # 线程池、启动恢复、关闭
│   │   ├── agent.py            # 对话 Agent 工具循环
│   │   ├── chat_tools.py       # Office / 联网 / 工作区工具
│   │   ├── chat.py             # 对话 system prompt
│   │   ├── profile.py          # 个人设定
│   │   ├── users.py            # 成员创建/Key 轮换
│   │   ├── analytics.py        # 成本与总览
│   │   └── evaluation.py       # 评测指标
│   └── static/                 # index.html / styles.css / apple.css / app.js
├── config/agents.yaml          # 4 个内置场景、主笔、评审、技能
├── third_party/                # Guizang PPT Skill（AGPL-3.0，直接内嵌）
├── scripts/
│   ├── run.ps1 / run.sh
│   ├── seed_demo.py            # 演示数据
│   ├── create_user.py          # 创建团队成员
│   ├── evaluate.py             # 评测
│   ├── screenshot.py           # 截图 + 布局审计
│   ├── export_training_data.py # 导出任务/终稿/评审/反馈/计划
│   └── build_distillation_data.py # 生成 teacher plan
├── eval/                       # 数据集、评测结果、蒸馏输出
├── docs/                       # 架构/设计/安全/部署/评测/路线图/技能来源/蒸馏
├── tests/                      # 89 个测试
├── data/                       # 运行时数据（不要提交）
├── .env                        # 本机配置（不要提交）
└── requirements*.txt
```

---

## 5. 核心数据流

### 5.1 对话

```text
用户消息
  → 保存 chat_messages
  → 读取 profile + 长期记忆 + 资料库
  → 组装 system prompt（含工具协议）
  → MAIN 模型输出 JSON：tool 或 final
  → 如果 tool：
       web_search / web_fetch / office_generate / workspace_*
       结果作为 user 消息回传
  → 最多 4 步
  → final 保存为 assistant message
  → 前端 Markdown 渲染
```

对话中生成 Office 文件时，文件落在 `data/chat/<session_id>/outputs`，记录在 `chat_artifacts`，回答里给出 `/api/chat/artifacts/<id>/download` 链接。

### 5.2 多 Agent 任务

```text
POST /api/tasks
  → 路由（手动/文件后缀/关键词/TOOL 模型）
  → 资料库检索
  → 技能匹配 + 场景规划 + 通用推理规划
  → 规划模型产出 reasoning_plan → 黑板
  → 主笔初稿（JSON）→ 黑板 draft_v1
  → 2 位 AUX 评审并行 → 评分/问题/建议
  → 不通过则主笔修订，最多 2 轮
  → 按场景选择交付技能（pptx/docx/xlsx/storyboard/code/markdown）
  → 产物落 data/tasks/<task_id>/outputs
  → 任务完成、用量汇总
```

任务级 SSE 事件让前端实时显示“谁在做什么”；这不是逐 token 流。

### 5.3 规划与蒸馏

```text
任务
  → 场景规划 + signature_planner + reasoning_planner
  → 结构化 reasoning_plan
  → 黑板 reasoning_plan
  → 主笔初稿参考计划
  → 评审 / 修订 / 交付
  → 可导出 reasoning_plan
  → teacher plan JSONL
  → 后续 SFT（训练不在仓库内）
```

规划技能只输出可审计的计划，不抓取闭源模型的私有思维链。

---

## 6. 复现准备

### 6.1 环境

- Python 3.11+；本机验证 **Python 3.13.6**
- 运行时不需要 Node.js
- Windows / Linux / macOS 均可
- 可选：Chrome 或 Edge（截图脚本）
- 可选：Docker（部署清单存在，但本机未做容器实测）

### 6.2 获取代码

当前目录不是 git 仓库；如果只是重跑：

```powershell
cd E:\dshwork\agent-platform
```

如果要在一个全新目录复现，复制代码并排除运行数据：

```powershell
robocopy E:\dshwork\agent-platform E:\dshwork\agent-platform-repro /E /XD data .venv __pycache__ .pytest_cache /XF .env
```

然后进入新目录，用 `.env.example` 创建自己的 `.env`。**不要复制当前 `.env` 到公开位置**，里面有你的 API Key。

### 6.3 创建虚拟环境并安装依赖

```powershell
cd E:\dshwork\agent-platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

跑测试/截图再装：

```powershell
python -m pip install -r requirements-dev.txt
```

Linux/macOS 把激活命令换成 `source .venv/bin/activate`。

---

## 7. 配置 .env

```powershell
Copy-Item .env.example .env
```

### 7.1 演示模式（不调用真实模型）

```env
AGENT_DEMO_MODE=auto
# LLM_BASE_URL / LLM_API_KEY / LLM_MODEL_MAIN 留空
```

`auto` 在没有 `LLM_BASE_URL + LLM_MODEL_MAIN` 时自动用 Mock。

### 7.2 真实模型（OpenAI 兼容）

```env
AGENT_DEMO_MODE=auto
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=sk-xxxxxxxx
LLM_MODEL_MAIN=deepseek-chat
LLM_MODEL_AUX=deepseek-chat
LLM_MODEL_TOOL=deepseek-chat
```

也可以先启动，再在页面「设置 → 模型连接」里填写；保存会写入 `.env` 并热加载，不需要重启。

当前 `.env` 里已有真实模型配置；**不要覆盖或外发**。要新建干净实例，优先使用新的 `AGENT_DATA_DIR` 或复制一份代码后用 `.env.example`。

---

## 8. 启动与首次使用

### 8.1 启动

```powershell
python run.py
```

或：

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

或：

```powershell
.\scripts\run.ps1
```

打开 <http://127.0.0.1:8010>，默认进入 `#/chat`。

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8010/api/health
```

`demo_mode` 为 `true` 是 Mock，`false` 是真实模型。

### 8.2 首次使用

1. 打开左侧「设置」：
   - 「Zode-Agent」：名称、人设、回答风格、默认场景、长期记忆、工作区根目录；
   - 「模型连接」：Base URL、API Key、MAIN/AUX/TOOL 模型；保存后点「测试连接」。
2. 回到「对话」：
   - 直接聊天；
   - 「联网」默认打开；
   - 「工作区」默认关闭，先填根目录再勾选；
   - 说“生成一份 PPT / Word / Excel，主题是……”可生成文件；
   - 说“搜索一下……”会联网并附来源；
   - 说“读取/修改工作区里的 xxx”前先勾选「工作区」。
3. 需要多 Agent 任务时，输入框里点「交给团队」，进入任务详情。

---

## 9. 测试、演示数据与团队模式

### 9.1 测试

```powershell
python -m pytest -q
```

当前应为 **89 passed**。测试使用临时数据目录和 Mock，不会调用真实模型，也不会改当前 `data/`。

### 9.2 演示数据（可选）

```powershell
python scripts\seed_demo.py --base-url http://127.0.0.1:8010
```

会创建：

- 1 份资料库文档；
- 1 个自定义「营销场景」；
- 6 个任务（PPT / Word / AIGC 分镜 / Coding / 通用 / 自定义营销场景）；
- `data/seed.json`，供截图脚本使用。

团队模式下追加 `--token <管理员或成员 API Key>`；自定义场景需要管理员权限。**演示数据会写进当前实例；不想混入个人数据时，请用新的 `AGENT_DATA_DIR` 或新副本。**

### 9.3 团队模式

- 打开「团队」页创建第一个成员；在没有 `AGENT_API_TOKEN` 时，第一个成员自动成为管理员，当前浏览器会用返回的 API Key 登录。
- API Key 只显示一次，服务端只保存 SHA-256 哈希。
- 也可以用 CLI：

```powershell
python scripts\create_user.py --name "管理员" --role admin --quota 100000
```

- 成员之间任务、资料库、偏好、成本隔离；管理员能看到全部。
- 每日 token 配额 `0` 表示不限；创建任务时预检查，Gateway 调用前再检查。

---

## 10. 评测、截图与蒸馏

### 10.1 评测

```powershell
python scripts\evaluate.py --base-url http://127.0.0.1:8010 --limit 4
```

默认读取 `eval/dataset.json`，结果写 `eval/results/`。真实模型评测会消耗 token；建议先用 `--limit` 小批量。

### 10.2 截图与布局审计

```powershell
python scripts\screenshot.py --base-url http://127.0.0.1:8010
```

- 需要先运行 `seed_demo.py` 生成 `data/seed.json`；
- 使用本机 Chrome/Edge，不下载额外浏览器；
- 团队模式追加 `--token <API Key>`。

### 10.3 蒸馏数据

```powershell
python scripts\export_training_data.py --out eval\training-data.jsonl
python scripts\build_distillation_data.py --limit 8 --out eval\distillation\teacher-plans.jsonl
```

- 第一条导出成功任务的终稿、评审、反馈、`reasoning_plan`；
- 第二条用配置的 MAIN 模型作为 teacher，按场景规划技能生成 chat 风格 JSONL；
- 演示模式下第二条会生成 Mock 计划；真实 teacher 需要真实模型并产生调用成本；
- 训练（LoRA/DPO）不在仓库内，见 [DISTILLATION.md](docs/DISTILLATION.md)。

---

## 11. 全新实例与从零重建

### 11.1 干净数据目录，保留当前实例（推荐）

当前 `data/` 里有你的对话和任务，`.env` 里有模型配置。不要直接删除它们。

```powershell
$env:AGENT_DATA_DIR = "E:\dshwork\agent-platform-fresh-data"
$env:AGENT_PORT = "8011"
$env:AGENT_DEMO_MODE = "true"   # 想用真实模型就删掉这一行
python run.py
```

- 新实例会创建全新的 SQLite 数据库；不会碰 `data/agent.db`。
- 端口用 8011，不会和当前 8010 冲突。
- 如果 `.env` 里有真实模型配置，`AGENT_DEMO_MODE=true` 会强制 Mock；删掉该环境变量后按 `.env` 的真实模式启动。
- 关闭这个 PowerShell 窗口/进程即可；数据在 `E:\dshwork\agent-platform-fresh-data`。

### 11.2 全新代码副本

```powershell
robocopy E:\dshwork\agent-platform E:\dshwork\agent-platform-repro /E /XD data .venv __pycache__ .pytest_cache /XF .env
cd E:\dshwork\agent-platform-repro
Copy-Item .env.example .env
```

然后按第 6–8 节安装依赖、配置 `.env`、启动。这样不会带走当前数据库和 API Key。

### 11.3 如果确实要清空当前实例

先停服务、备份，再删除运行数据：

```powershell
Copy-Item E:\dshwork\agent-platform\data E:\dshwork\agent-platform-data-backup -Recurse
Copy-Item E:\dshwork\agent-platform\.env E:\dshwork\agent-platform.env.backup
# 停服务后，只删除运行数据；保留 .env 和代码
Remove-Item -Recurse -Force E:\dshwork\agent-platform\data\agent.db*
Remove-Item -Recurse -Force E:\dshwork\agent-platform\data\tasks
Remove-Item -Recurse -Force E:\dshwork\agent-platform\data\knowledge
Remove-Item -Recurse -Force E:\dshwork\agent-platform\data\chat
Remove-Item -Force E:\dshwork\agent-platform\data\seed.json
```

重启后会重建空库。**不要把 `.env` 备份发给别人。**

### 11.4 从零重写的实现顺序

1. **配置与入口**：`config.py`、`run.py`、`.env.example`、`main.py`，先让 `/api/health` 能返回。
2. **数据库与模型**：`database.py`、`models.py`，先建 tasks / events / blackboard / reviews / artifacts / usage。
3. **LLM Gateway**：`gateway.py` + `mock_llm.py`，先支持 chat、JSON 解析、usage。
4. **场景与路由**：`config/agents.yaml`、`agents.py`、`router.py`。
5. **提示词与契约**：`prompts.py`，先定 office/aigc/coding/general 的 JSON schema。
6. **编排器**：`orchestrator.py` + `blackboard.py` + `events.py`。
7. **Skill 注册与执行**：`skills/registry.py`、`base.py`、`builtin/`。
8. **任务 API 与 worker**：`services/tasks.py`、`api/tasks.py`，加 SSE、取消、重试、反馈、下载。
9. **RAG**：`rag/`、`api/knowledge.py`。
10. **对话 Agent**：`services/agent.py`、`services/chat_tools.py`、`api/chat.py`、`api/profile.py`、`api/settings.py`。
11. **前端**：`index.html`、`styles.css`、`apple.css`、`app.js`。
12. **团队、配额、成本**：`api/users.py`、`services/users.py`、`core/quota.py`、`services/analytics.py`。
13. **评测与蒸馏**：`eval/dataset.json`、`services/evaluation.py`、`scripts/evaluate.py`、`scripts/export_training_data.py`、`scripts/build_distillation_data.py`。
14. **测试与截图**：`tests/`、`scripts/screenshot.py`。

---

## 12. 验证清单

- [ ] `python -m pytest -q` 通过（当前 89 个）。
- [ ] `GET /api/health` 返回 `status: ok`，`demo_mode` 符合预期。
- [ ] `/#/chat` 能发消息；`/#/settings` 能读/存 Agent 设定。
- [ ] 设置真实模型后，`/api/health` 显示 `demo_mode: false`；对话不再返回 Mock 文案。
- [ ] 对话里能生成 `.pptx` / `.docx` / `.xlsx` 并下载。
- [ ] 勾选「联网」后，搜索类问题返回来源；天气类问题能抓取页面正文。
- [ ] 设置工作区根目录并勾选「工作区」后，能列目录/读文件/写文件；`.env` 被拒绝。
- [ ] `/#/tasks` 能看任务列表；`/api/tasks/{id}/events` 能收到 SSE。
- [ ] 创建第一个团队成员后进入团队模式；成员数据隔离；管理员可见全部。
- [ ] `scripts/seed_demo.py` 后 `scripts/screenshot.py` 能跑通。
- [ ] `scripts/build_distillation_data.py --limit 1` 能生成 teacher plan JSONL。

---

## 13. 常见问题

**Q：启动后一直是 Mock？**
A：检查 `.env` 的 `LLM_BASE_URL`、`LLM_MODEL_MAIN`、`AGENT_DEMO_MODE`；`auto` 需要前两项非空；`true` 会强制 Mock；`false` 在未配置时会报错。看 `/api/health` 的 `demo_mode`。

**Q：`No module named app`？**
A：从项目根目录运行；脚本会把项目根加入 `sys.path`。不要直接在 `scripts/` 目录里用相对路径启动。

**Q：脚本报 `no such table`？**
A：先启动一次服务，或确认脚本调用了 `init_db()`。`build_distillation_data.py` 已内置 `init_db()`。

**Q：端口被占用？**
A：改 `AGENT_PORT`（或 `--port`），或停掉占用 8010 的旧服务。当前实例运行在 8010。

**Q：联网搜索失败？**
A：先确认 `AGENT_WEB_SEARCH_ENABLED=true`，网络能访问 Bing；Bing 可能被地区/反爬限制。可以用 `web_fetch` 打开具体公网页面，或后续换 SearXNG / Serper / Brave。

**Q：工作区写文件失败？**
A：确认设置里的「工作区根目录」存在且可写；只能访问该目录内；拒绝 `.env` / `.git` / `.ssh`；只支持 UTF-8 文本，单文件 1MB；不执行 shell。

**Q：Office 生成失败？**
A：看任务/对话错误；确认内置技能在 `/api/skills` 中是启用的；生成的文件在 `data/chat/<session>/outputs` 或 `data/tasks/<task>/outputs`。

**Q：截图脚本报错？**
A：先 `seed_demo.py` 生成 `data/seed.json`；确认本机有 Chrome/Edge；团队模式要带 `--token`。

**Q：Docker 能直接跑吗？**
A：`Dockerfile`、`docker-compose.yml`、`deploy/k8s/all-in-one.yaml` 是单副本参考清单；本机没有 Docker，未做容器实测。SQLite + 进程内线程池 + 本地文件不适合多副本。

**Q：为什么训练没做？**
A：当前只做到“规划/teacher plan 数据生成 + 导出”；LoRA/DPO 需要你确认训练框架、GPU 和数据合规后再接。

---

## 14. 当前状态与已知限制

截至本文档生成时：

- 代码目录：`E:\dshwork\agent-platform`
- 当前实例：<http://127.0.0.1:8010>
- 当前模型：真实模式，DeepSeek-V4.1-Flash
- 当前数据：保留 2 个对话、1 个任务；不要直接删除 `data/` 或 `.env`
- 测试：89 passed
- 当前目录不是 git 仓库

### 已知限制

- 没有逐 token 流式输出（只有任务级 SSE）；
- 没有 SSO / LDAP / 企业微信 / RBAC / 部门共享空间；
- 用户技能是子进程 + 审计钩子，不是容器级安全边界；
- 单副本 SQLite + 进程内线程池 + 本地文件，不适合多实例；
- Docker/K8s 清单未做容器实测；
- Office 模板仍使用纸墨配色，UI 是 Apple-inspired 主题；
- 蒸馏只做到规划和 teacher plan 数据，没有 LoRA/DPO 训练；
- 没有完整 JSON Schema 布局重构和组件市场；
- 内嵌 Guizang PPT Skill（AGPL-3.0），因此整体按 AGPL-3.0 分发，见 `LICENSE` 与 `THIRD_PARTY_NOTICES.md`。

---

## 15. 相关文档

- [README](README.md)：完整功能、API、配置与限制
- [ARCHITECTURE](docs/ARCHITECTURE.md)：分层、数据模型、编排、Gateway、扩展点
- [DESIGN](docs/DESIGN.md)：视觉 brief、页面结构、设计 token、验证记录
- [SECURITY](docs/SECURITY.md)：安全边界、工作区/联网/技能沙箱、上线清单
- [DEPLOYMENT](docs/DEPLOYMENT.md)：本地 / Docker / K8s、团队引导、备份
- [EVALUATION](docs/EVALUATION.md)：评测集、指标、运行方式
- [ROADMAP](docs/ROADMAP.md)：对照方案 Phase 1–4 与第十四章
- [SKILL_SOURCES](docs/SKILL_SOURCES.md)：高星仓库、星数、许可与内嵌方式
- [DISTILLATION](docs/DISTILLATION.md)：规划技能、teacher plan 数据与训练边界
- [BRAND](docs/BRAND.md)：Zode-Agent Logo、颜色与使用规范
- [GPT6_PROMPT_RESEARCH](docs/GPT6_PROMPT_RESEARCH.md)：GPT-6.3 Astra 公开提示词研究与惊艳质量映射
- [REPRODUCE](docs/REPRODUCE.md)：更详细的复现与故障排查

---

**一句话总结**：这是一个“对话优先、任务兜底、技能交付、可评测、可蒸馏”的个人 Agent 工作台；先把 `requirements.txt` 装好，复制 `.env.example` 为 `.env`，`python run.py` 即可从零跑起来。
