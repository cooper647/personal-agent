# 分享说明 / Quick Start

这是一个从我的「Zode-Agent」项目整理出的**干净发布包**，不包含我的 API Key、个人对话、任务数据和工作区文件。

## 包里有什么

- 完整代码：`app/`、`config/`、`scripts/`、`tests/`
- Guizang PPT Skill：`third_party/guizang-ppt-skill/`（AGPL-3.0）
- 文档：`README.md`、`PROJECT_GUIDE.md`、`docs/`
- 示例配置：`.env.example`
- 示例资料：`examples/`
- 演示截图：`screenshots/`
- 评测集：`eval/dataset.json`
- Docker / K8s 参考清单：`Dockerfile`、`docker-compose.yml`、`deploy/`

## 包里没有什么

- `.env`（包含 API Key）
- `data/`（对话、任务、资料库、生成的产物）
- `workspace/`（你的工作区）
- `eval/training-data.jsonl`、`eval/results/`、`eval/distillation/`（可能包含任务数据）
- `.venv/`、`__pycache__/`、`.pytest_cache/`

## 快速开始

### 1. 环境

- Python 3.11+（我在 3.13.6 上验证）
- 不需要 Node.js
- Windows / Linux / macOS 均可

### 2. 安装依赖

Windows PowerShell：

```powershell
cd agent-platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

如果 PowerShell 禁止激活脚本，可以临时用：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

Linux/macOS：

```bash
cd agent-platform
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 3. 配置

```powershell
Copy-Item .env.example .env
```

**先用 Mock 跑通：** 保持 `AGENT_DEMO_MODE=auto`，`LLM_*` 留空即可，不需要任何 API Key。

**接入真实模型：** 在 `.env` 里填你自己的 OpenAI 兼容端点：

```env
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=sk-你的-key
LLM_MODEL_MAIN=deepseek-chat
LLM_MODEL_AUX=deepseek-chat
LLM_MODEL_TOOL=deepseek-chat
```

也可以启动后在「设置 → 模型连接」里填写，保存后热加载。

### 4. 启动

```powershell
python run.py
```

打开 <http://127.0.0.1:8010>。

默认进入对话页。没有模型 Key 时是 Mock 演示模式；填入自己的 Key 后切换到真实模型。

### 5. 验证

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

当前应有 **89 passed**。

## 第一次使用建议

1. 「设置 → Zode-Agent」：设置名称、人设、回答风格、默认场景、长期记忆、工作区根目录。
2. 「设置 → 模型连接」：填自己的 Base URL、API Key、模型；保存并测试连接。
3. 回到「对话」：
   - 直接聊天；
   - 「联网」默认打开；
   - 「工作区」默认关闭，填好根目录后再勾选；
   - 说“生成一份 PPT/Word/Excel，主题是……”可生成文件；
   - 说“搜索一下……”会联网并附来源。
4. 多 Agent 任务点「交给团队」。

## 注意

- **不要把你的 `.env` 发给别人。**
- 不要提交 `data/` 和 `workspace/`；它们包含个人数据。
- 当前 `data/` 和 `.env` 不在发布包里；朋友需要用自己的 Key 或先用 Mock。
- 截图是演示数据，不是个人对话。
- Docker / K8s 清单是单副本参考，未做容器实测；SQLite + 进程内线程池 + 本地文件不适合多副本。
- 用户技能默认关闭执行；开启前请了解子进程沙箱不是容器级安全边界。
- 项目内嵌 Guizang PPT Skill（AGPL-3.0），因此整体按 AGPL-3.0 分发；详见根目录 `LICENSE` 与 `THIRD_PARTY_NOTICES.md`。

## 更多文档

- [README](README.md)：完整功能、API、配置与限制
- [PROJECT_GUIDE](PROJECT_GUIDE.md)：项目讲解与复现
- [ARCHITECTURE](docs/ARCHITECTURE.md)：架构与数据流
- [SECURITY](docs/SECURITY.md)：安全边界
- [DEPLOYMENT](docs/DEPLOYMENT.md)：本地 / Docker / K8s
- [DISTILLATION](docs/DISTILLATION.md)：规划与蒸馏数据
- [SKILL_SOURCES](docs/SKILL_SOURCES.md)：高星 Skill 来源与许可
