# 实施路线图与当前进度

> 对照《专属 Agent 系统建设方案.md》第九章。状态以当前仓库为准。

## Phase 1（2~4 周）：跑通单场景闭环

| 项 | 状态 | 说明 |
|---|---|---|
| LLM Gateway：统一调用 + 模型分级 + token 打点 | ✅ | `core/gateway.py`；MAIN/AUX/TOOL；重试/降级/预算/成本 |
| 办公场景主 Agent | ✅ | `config/agents.yaml` 的 office；PPT/DOCX/XLSX 三种交付 |
| 2~3 个内置 Skill | ✅ | 6 个：pptx / docx / xlsx / storyboard / code_project / markdown |
| 最简前端：对话 + 文件下载 | ✅ | 对话 + 任务详情 + 产物下载；另含技能/资料库/成本 |
| 验收：一句话生成合格 PPT，成本可查 | ✅ | Mock 与真实模型都可跑；成本账本可查 |

**超出 Phase 1 的部分**：AIGC/Coding 场景、RAG、评审闭环、SSE、暗色主题。

## Phase 2（3~4 周）：多 Agent + 评审闭环

| 项 | 状态 | 说明 |
|---|---|---|
| 黑板与事件驱动编排 | ✅ | `blackboard.py` + `orchestrator.py`；事件落 `task_events` |
| AUX 评审 Agent，产出→评审→修订 | ✅ | 每场景 2 位评审；均分 ≥8 且无 high 问题通过；最多 2 轮 |
| 视野裁剪 | ✅ | 评审只看原始任务 + 初稿 |
| 上下文压缩 | ⚠️ | 评审输出结构化 + 修订时只带上一版与评审意见；尚未做长对话摘要压缩 |
| 条件激活 | ✅ | `fast` / `review=false` / 通用短任务 / 最大轮次 0 |
| 验收：质量提升，成本 ≤ 全主模型 40% | ⚠️ | 设计上满足（评审走 AUX、视野裁剪、结构化），但尚未用真实模型做 A/B 成本对比 |

## Phase 3（3~4 周）：全场景 + Skill 体系

| 项 | 状态 | 说明 |
|---|---|---|
| 场景路由器 | ✅ | 手动 / 规则 / TOOL 分类 / 降级 |
| AIGC 短剧场景 | ✅ | 剧本/分镜/提示词；导出 md + docx |
| Coding 场景 | ✅ | 代码/README/测试打包 zip；不执行代码 |
| Skill 注册中心 | ✅ | 扫描 SKILL.md、同步 DB、启停 |
| 动态匹配 | ✅ | 向量 + 关键词；只注入 top-k |
| 执行沙箱 | ⚠️ | 内置技能进程内；用户技能子进程 + 超时 + 静态扫描；**未实现容器隔离** |
| 资料库 RAG | ✅ | 多格式解析、切分、本地/远程 embedding、混合检索、任务引用 |
| 验收：三类任务自动路由，资料可被引用 | ✅ | 已通过测试与真实 UI 验证 |

## Phase 4（4~6 周）：可定制前端 + 用户自定义

| 项 | 状态 | 说明 |
|---|---|---|
| Schema 驱动的组件化前端 | ✅/⚠️ | 新增「画布」页：布局 JSON + 组件注册表；对话页/任务页仍保留手工布局 |
| 用户自定义场景域 / 专家卡片 | ✅ | 「场景」页可增删改自定义场景：主笔、人设、评审、技能、输出契约；内置只读 |
| 上传 Skill | ✅/⚠️ | 接口/校验/注册/审计钩子沙箱子进程已完成；默认仍关闭执行 |
| 组件注册 / 组件市场 | ⏳ | 未实现 |
| 成本仪表盘 | ✅ | 已实现 |
| 长期记忆 | ✅/⚠️ | `memories` 表 + API + 提示词注入；按成员隔离；无管理 UI |
| 满意度反馈回流 | ✅/⚠️ | 任务详情可提交采纳/评分/评论，落 `task_feedback` 并进入总览统计；DPO 数据构造未做 |
| 个人对话工作台 | ✅ | 默认入口：多会话、历史消息、直接对话、资料库检索、交给团队 |
| 对话工具调用 | ✅ | Office 生成、Bing 联网搜索 + 网页正文抓取、工作区读写；JSON 工具协议，最多 4 步 |
| 场景规划技能 | ✅ | office / aigc / coding / reasoning + signature 五个 planner；先产出可审计计划再写初稿 |
| 场景扩展技能 | ✅ | 8 个扩展技能按关键词追加：数据分析、研究简报、剧本、提示词、代码评审、安全审查、测试计划、会议纪要 |
| Guizang HTML PPT | ✅ | 直接内嵌 `op7418/guizang-ppt-skill`（AGPL-3.0）；杂志风 / 瑞士风单文件 HTML；对话与任务均支持 |
| PPT 配图 | ✅ | Bing 图片搜索 / 网页抓图 / 下载 / 压缩 / 插入；本地图片、URL、搜索词、网页地址；PPTX 与 Guizang HTML 都支持 |
| 蒸馏数据 | ✅/⚠️ | `reasoning_plan` 入黑板；导出包含计划；teacher plan JSONL 脚本已提供；训练编排未做 |
| Markdown 渲染 | ✅ | 前端渲染粗体/列表/链接/代码块；提示词约束少用 `**` 和 `-` |
| Apple-inspired UI | ✅ | 系统字体、毛玻璃侧栏、白色圆角卡片、蓝色主操作、iMessage 式对话气泡、暗色模式；`apple.css` 覆盖层 |
| 个人设定 / 模型连接 | ✅ | 名称/人设/风格/默认场景/长期记忆；模型配置写入 `.env` 并热加载；测试连接 |
| 团队模式 | ✅/⚠️ | API Key 成员、任务/资料/偏好/成本隔离、管理员视图、每日配额；SSO/RBAC 未做 |
| 评测集 | ✅ | 8 个任务 + 评测脚本 + 结果 JSON；真实模型基线待跑 |
| 部署清单 | ✅/⚠️ | Dockerfile / Compose / K8s 单副本清单已提供；本机无 Docker 未实测 |
| 验收：不写代码新增场景与技能 | ✅/⚠️ | 场景可在 UI 新增；技能可上传（需开启用户技能执行） |

## 方案第十四章：思维链蒸馏与中期训练

| 项 | 状态 | 说明 |
|---|---|---|
| 第 0 档 CoT 范式蒸馏 | ⏳ | 当前提示词已有场景规范，但未做教师 CoT 收集与范式归纳 |
| 第 1 档 SFT + LoRA | ⏳ | 任务/评审/产物/偏好已结构化落库，可作为样本来源；训练流水线未实现 |
| 第 2 档继续预训练 | ⏳ | 不在 MVP 范围 |
| 数据飞轮 | ⚠️ | 数据资产已就绪；尚无自动清洗、评测、灰度替换 |

## 2026-12-22 增量

- 团队模式：`users` 表、API Key 哈希、`owner_id` 隔离、管理员视图、每日 token 配额、团队页与创建用户 CLI。
- 反馈：`task_feedback` 表、任务详情反馈面板、Dashboard 满意度统计。
- 评测：`eval/dataset.json`、`scripts/evaluate.py`、结果 JSON。
- 数据飞轮：`scripts/export_training_data.py` 导出任务/终稿/评审/反馈 JSONL；训练编排未做。
- 部署：`Dockerfile`、`docker-compose.yml`、`deploy/k8s/all-in-one.yaml`（单副本参考）。
- 沙箱：用户技能子进程增加审计钩子（阻断网络/子进程/ctypes，限制读写路径）；仍非容器。
- 迁移：`init_db()` 自动为旧库补 `owner_id` 列。
- 自定义场景：`custom_scenes` 表、`/api/scenes`、场景编辑器页面、输出契约与显式技能选择。
- Schema 画布：`/api/layout`、组件注册表、布局 JSON 编辑、按成员保存、恢复默认。
- 个人工作台：默认对话入口、会话历史、Agent 人设/记忆、模型连接设置（写 `.env` + 热加载）、演示模式标注；首页不再使用产品介绍式 hero。
- Apple-inspired UI：系统字体、毛玻璃侧栏、白色圆角卡片、蓝色主操作、iMessage 式气泡、暗色模式；页面主标题收敛为功能名。
- 对话工具：`office_generate` 直接生成 docx/pptx/xlsx；`web_search` + `web_fetch` 搜索并抓取正文；`workspace_*` 受限工作区读写；Markdown 渲染修复。
- 场景规划与蒸馏：`office_planner` / `aigc_planner` / `coding_planner` / `reasoning_planner` / `signature_planner`；规划写入 `reasoning_plan`；teacher plan 数据脚本。
- 扩展技能：`office_data_analyst`、`office_research_brief`、`aigc_script_writer`、`aigc_video_prompt`、`coding_code_review`、`coding_security_audit`、`coding_test_plan`、`general_meeting_notes`。

## 接下来最值得做的 7 件事（按优先级）

1. **真实模型评测**：用现有评测集跑 MAIN/AUX/评审轮次的 A/B，填上真实成本与质量数据。
2. **容器级沙箱**：把用户技能与代码执行放进无网络、资源限额的 Job；审计钩子只是过渡。
3. **PostgreSQL + 外部队列**：多 worker、任务重试、幂等、取消；预算/配额预留改为共享限流。
4. **SSO / 团队空间**：OIDC/LDAP/企业微信；`team_id`、部门共享资料库与任务看板。
5. **流式体验**：逐 token 输出 + Agent 状态卡实时推送。
6. **评测驱动的成本优化**：对比 MAIN/AUX 档位、评审轮次、视野裁剪的真实成本与质量。
7. **数据飞轮**：满意度反馈 → 偏好数据 → 蒸馏样本 → 评测 → 灰度替换 AUX 档。

## 不打算在 MVP 阶段做的

- 全参数继续预训练（方案第 2 档）。
- 组件市场。
- 复杂 DAG 编排 / 人工审批流。
- 多模态视频生成（当前只输出分镜与提示词）。
- 浏览器自动化 / 桌面端。

## 里程碑建议

| 里程碑 | 目标 | 完成标志 |
|---|---|---|
| M1 可用 | 单场景 + 产物 + 成本 | 本仓库当前状态 |
| M2 可信任 | 评测集 + 真实模型 A/B + 审计 | 失败率、成本、质量有数据 |
| M3 可共享 | 容器隔离 + SSO + 团队空间 | 3~5 个同事可安全试用（当前已有 API Key 团队模式） |
| M4 可演进 | 数据飞轮 + 蒸馏 AUX | 领域模型替换后成本下降、质量不降 |
