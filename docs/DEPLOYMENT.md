# 部署指南

## 1. 本地运行

```powershell
cd E:\dshwork\agent-platform
python -m pip install -r requirements.txt
python run.py
```

`run.py` 读取 `.env` 中的 `AGENT_HOST` / `AGENT_PORT`；没有 `.env` 时默认 `127.0.0.1:8010`，并在没有模型 Key 时进入 Mock 演示模式。

## 2. Docker Compose

```powershell
copy .env.example .env
docker compose up --build
```

- 镜像基于 `python:3.12-slim`，以 UID 10001 的非 root 用户运行。
- 数据卷 `agent-data` 挂载到 `/app/data`。
- 默认端口 `8010`。
- `.env` 需要至少包含模型配置（或保持空以使用 Mock）与可选的 `AGENT_API_TOKEN`。

**注意**：本机没有 Docker，`Dockerfile` 与 `docker-compose.yml` 未做容器实测；首次使用请先检查构建日志与健康检查。

## 3. Kubernetes

参考 `deploy/k8s/all-in-one.yaml` 与 `deploy/k8s/README.md`。

```bash
docker build -t registry.internal/agent-platform:0.2.0 .
docker push registry.internal/agent-platform:0.2.0
kubectl apply -f deploy/k8s/all-in-one.yaml
```

- 当前是**单副本**：SQLite + 进程内线程池 + 本地文件，不能横向扩容。
- Secret 中配置 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL_MAIN` 等；不配置则 Mock。
- 首次管理员：设置 `AGENT_API_TOKEN`，或在 Pod 内执行 `python scripts/create_user.py --name 管理员 --role admin`。
- 多副本前必须完成：PostgreSQL、Redis/Celery（或 Temporal）、对象存储、共享预算限流器。

## 4. 个人 Agent 初始化

1. 打开 `/#/chat`，默认进入个人对话工作台。
2. 进入「设置」：
   - 「Zode-Agent」：填写名称、人设、回答风格、默认场景、长期记忆、工作区根目录；
   - 「模型连接」：填写 Base URL、API Key、MAIN/AUX/TOOL 模型，保存并测试连接。
3. 保存会写入项目根目录 `.env` 并热加载，无需重启。
4. 没有配置模型时会进入演示模式，对话里会明确标注；不会自动创建示例任务。
5. 对话输入框旁有「联网」「工作区」开关；需要多 Agent 协作时点「交给团队」。
6. 工作区只允许在设置根目录内读写 UTF-8 文本；`.env` / `.git` / `.ssh` 被禁止；不执行 shell。

## 5. 团队模式引导

1. 浏览器打开 `/#/team`。
2. 创建第一个成员。没有 `AGENT_API_TOKEN` 时，服务端会强制把第一个成员设为管理员；当前浏览器会自动使用该成员的 API Key 登录。
3. 保存页面显示的 API Key（只显示一次）。
4. 后续成员用各自 API Key 登录；管理员可以在团队页停用、轮换 Key、调整每日配额、删除成员。

CLI 方式：

```powershell
python scripts/create_user.py --name "张三" --role member --quota 50000
```

- 配额单位是 token/天；`0` 表示不限制。
- 任务、资料库、偏好、成本按成员隔离；管理员可查看全部。
- 已有单用户任务 `owner_id` 为空，只有管理员可见。

## 6. 数据与备份

- 默认数据目录：`data/`。
- SQLite：`data/agent.db`（含 WAL 文件）。
- 产物：`data/tasks/<task_id>/outputs/`。
- 资料库原文件：`data/knowledge/<doc_id>/`。
- 用户技能：`data/skills/<name>/`。
- 升级前备份 `data/`；旧库启动时会自动补 `owner_id` 等新增列（轻量迁移），但不会自动重建被修改的旧约束。
- 没有 Alembic 版本管理；跨版本大改前建议导出任务/资料或重建数据库。

## 7. 技能沙箱

- 默认 `AGENT_ALLOW_USER_SKILLS=false`。
- 开启后，用户技能在子进程运行：`python -I -X utf8 app/skills/_sandbox_entry.py <skill.py>`。
- 子进程审计钩子会阻断：网络 socket、subprocess、os.system/exec/spawn、ctypes.dlopen；文件写入仅允许任务工作区，读取限制在任务工作区、技能目录与 Python 安装目录。
- 仍有静态危险模式扫描与 60 秒超时。
- **这不是容器级隔离**。生产必须把用户技能放到无网络、只读根文件系统、资源限额的独立容器/K8s Job。

## 8. 生产检查清单

- [ ] 关闭 Mock，配置真实模型或公司 LLM 网关。
- [ ] 设置强 `AGENT_API_TOKEN`，或完成团队管理员初始化。
- [ ] 确认 `AGENT_ALLOW_USER_SKILLS` 与容器隔离策略。
- [ ] HTTPS + 反向代理；不要直接暴露 `8010`。
- [ ] 每日配额、任务预算、上传大小限制。
- [ ] 备份与恢复演练。
- [ ] 数据分级与脱敏；敏感资料不入 RAG。
- [ ] 审计日志、保留期限、删除流程。
- [ ] 多实例前替换 SQLite / 线程池 / 本地文件 / 进程内预算预留。
