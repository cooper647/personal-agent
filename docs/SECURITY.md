# 安全边界与上线检查

> 这是一个**单用户、本地优先的 MVP**。下面的「当前已做」不等于生产安全；「上线前必须做」是按方案第十三章整理的最低清单。

## 1. 当前已做

### 1.1 访问控制

- 默认无登录；设置 `AGENT_API_TOKEN` 或创建团队成员后，除 `/api/health`、`/api/config`、`/`、`/favicon.svg`、`/static/*` 外，所有 `/api/*` 需要令牌。
- 支持 `Authorization: Bearer <token>`、`X-API-Key`。为了 EventSource 与下载链接，`?token=` **只在 `/events` 和 `/download` 路径**被接受；其他接口忽略 query token。
- 令牌比较使用 `hmac.compare_digest`；成员 API Key 只保存 SHA-256 哈希，明文只在创建/轮换时返回一次。
- 第一个成员在没有 `AGENT_API_TOKEN` 时会被强制设为管理员；管理员可创建/停用/删除成员、轮换 Key、设置每日 token 配额。
- 模型连接配置只允许管理员修改；`GET /api/settings/model` 只返回是否已配置 API Key，不回传明文；保存会写项目根目录 `.env`。生产建议改用 Secret Manager / 环境变量注入，并限制 `.env` 文件权限。
- 个人对话会话按 `owner_id` 隔离；管理员不会自动看到成员对话。
- 响应带基础安全头：`X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy` 与 CSP。
- 前端令牌只存 `localStorage`；不写入服务端数据库。
- 下载链接与 SSE 会附带 query token；这意味着 token 可能出现在浏览器历史/代理日志里。生产建议改用短时签名 URL 或 Cookie 会话。

### 1.2 文件与路径

- 上传文件名做 basename + 非法字符清洗 + 长度截断。
- 上传按 1 MB 分块读取，超过 `AGENT_MAX_UPLOAD_MB` 立即返回 413；不会先把整个请求体读进内存再判断。
- 产物路径必须位于任务工作区；下载前再次校验 `path.resolve()` 在 `data/tasks/{task_id}` 内。
- zip 上传校验：拒绝绝对路径、`..`、过多文件、加密包、异常压缩比、解压后过大；解压时按**实际写出字节**再次限制，而不是只信中央目录声明的大小。坏 zip 返回 400。
- 任务产物目录按 `task_id` 隔离；删除任务时删除对应目录。
- 任务状态用原子 `queued → running` 领取；取消/删除/重试不会与 Worker 互相覆盖状态。排队中取消只由 API 发一次终态事件，Worker 抢不到领取权会直接退出。
- Excel 单元格强制按文本写入，`= + - @` 等开头的内容不会被当作公式。
- Worker 启动异常（配置错误、orchestrator 初始化失败）会把任务落到 failed，不会永久卡在 queued。

### 1.3 用户技能

- 默认 `AGENT_ALLOW_USER_SKILLS=false`，上传接口直接返回 403。
- 开启后：子进程执行、60 秒超时、裁剪环境变量、静态扫描危险模式（`subprocess/socket/requests/urllib/httpx/ctypes/pickle/eval/exec/__import__/os.system/shutil.rmtree`）。
- 子进程还加载审计钩子：阻断网络、subprocess、os.system/exec/spawn、ctypes.dlopen；文件写入仅限任务工作区，读取限制在任务工作区、技能目录与 Python 安装目录。
- 与内置技能同名的上传会被拒绝；扫描时用户技能也不能覆盖同名内置技能。
- 用户技能作为扩展技能执行：主产物仍由内置技能生成，匹配到的用户技能追加产物；单个扩展失败只发 warning，不阻塞主交付。
- 产物路径校验在 `data/tasks/{task_id}/outputs` 内。
- **审计钩子不是容器**：可以被 Python 层面的技巧绕过；生产仍应使用无网络容器。

**这仍不是安全沙箱**：子进程可以读文件系统、访问网络（如果环境允许）、消耗 CPU/内存；静态扫描可被绕过。

### 1.4 提示词与资料

- 资料库内容以 JSON 数组形式放入提示词，并明确标记为「不可信外部数据」；用户偏好同样声明为数据而非高优先级指令。
- 自定义场景只能由管理员增删改；配置只包含文本、技能名与输出契约，不执行任意代码；内置场景 id 被保留，不能覆盖。
- 画布布局 JSON 只允许组件类型/跨度/列数，由 Pydantic 校验并按成员存储；前端未知组件只显示占位，不执行布局中的代码。
- 对话工具循环有明确白名单：`office_generate`、`web_search`、`workspace_list/read/write`；工具结果回传给模型，模型不能执行任意命令。
- 工作区工具只能访问用户在设置里指定的根目录；拒绝 `..` 越界、符号链接逃逸、`.env`、`.git`、`.ssh`；只读写 UTF-8 文本，单文件 1MB；不提供 shell。
- 联网搜索会向 Bing 发送查询词，可能暴露查询内容；结果作为不可信外部数据注入，不执行其中指令。`web_fetch` 只允许公网 HTTP/HTTPS，拒绝内网、回环、链路本地和保留地址，限制重定向次数与正文长度。需要更强隐私时可关闭联网或换成自建 SearXNG。
- PPT 配图同样走公网 HTTP/HTTPS 校验：图片下载拒绝内网/回环/保留地址，限制 8MB，校验 content-type，统一转 JPEG 并缩到 1600px；本地图片只能从工作区读取。网页抓图会解析公网 HTML 的 `img`/`srcset`/`og:image`，限制页面大小 4MB、候选 24 个、最多尝试 12 个；图片来自公开搜索结果或用户指定网页，正式发布前需确认版权/授权。
- 对话生成的 Office 文件按会话归属校验下载；`chat_artifacts` 路径必须落在 `data/` 内。
- 评审 Agent 只看初稿与原始任务，降低上下文污染面。
- 模型输出必须符合 JSON 契约；技能执行前会做结构归一化。
- Excel 输出强制文本，避免公式注入。
- 没有把 API Key 写入任务工作区或前端。

### 1.5 成本护栏

- 每任务 token 预算 `AGENT_MAX_TASK_TOKENS`，按「已用 + 进程内预留 + 本次估算」检查；并行评审、重试、fallback 与检索 embedding 都受同一预算约束。
- 每位成员每日 token 配额 `users.daily_token_quota`（0=不限）；创建任务时预检查，Gateway 每次调用前再检查。
- 评审轮次上限 `AGENT_MAX_REVIEW_ROUNDS`，默认 2；阈值 8.0。
- 单文件上传上限 `AGENT_MAX_UPLOAD_MB`，默认 20 MB；按块读取并在超限时立即拒绝。
- 预算预留是**进程内**的；多 worker/多实例部署需要换成 Redis/DB 共享限流器。

## 2. 已知风险

| 风险 | 说明 | 当前缓解 | 生产建议 |
|---|---|---|---|
| 只有成员级隔离 | 任务/资料/偏好/成本按 `owner_id` 过滤；没有团队/部门共享空间 | 团队模式 + 管理员视图 | 引入 `team_id`、共享空间与更细粒度权限 |
| 无 SSO/RBAC | API Key 团队模式；没有 OIDC/LDAP/企业微信 | 管理员可停用/轮换/删除 | 接入公司 SSO 与角色模型 |
| 用户技能可逃逸 | 子进程 + 审计钩子不是容器 | 默认关闭 + 静态扫描 + 网络/子进程阻断 | 每任务容器、无网络、只读根、资源限额、人工审核 |
| 产物下载 token 在 URL | `<a>` 无法带头 | 本地使用 | 短时签名 URL / Cookie |
| 提示词注入 | 资料/任务文本可能诱导模型 | 标注不可信、结构化输出 | 输入审核、工具白名单、输出审核 |
| 模型供应商数据出境 | 任务文本会发给 LLM | 可在内网换私有模型 | 公司安全网关、脱敏、审计 |
| 事件流/日志含敏感内容 | 黑板、评审、产物预览落库 | 本地 SQLite | 数据分级、保留期限、加密、访问审计 |
| 线程池无持久化 | 重启丢任务 | 启动标记失败 | 外部队列 + 重试 + 幂等 |
| 文件无病毒扫描 | 上传资料/技能 | 类型/大小限制 | ClamAV/网关扫描 |
| 无内容审核 | 生成内容可能不当 | 人工复核 | 审核服务 + 免责声明 |
| 轻量迁移无版本管理 | `create_all` 只建新表；旧库靠 `ALTER TABLE` 补列 | 已补 `owner_id` | 引入 Alembic；升级前备份 `data/agent.db` |
| 预算预留仅进程内 | 多 worker 不能共享预留 | 单进程 | Redis/DB 共享限流器 |

## 3. 上线前检查清单（内网 / 公网）

### 身份与权限

- [ ] 接入公司 SSO（OAuth2 / OIDC / LDAP / 企业微信 / 钉钉）。
- [ ] 用户表、角色、任务/资料/产物的 `tenant_id` 或 `owner_id`。
- [ ] 初始化管理员与成员 API Key；保存一次性返回的 Key；为每人设置每日 token 配额。
- [ ] 管理员与普通用户分离；Skill 上传/启停仅管理员。
- [ ] 每人每日 token / 成本配额；超限拒绝或降级到小模型。
- [ ] 审计日志：谁在何时让哪个 Agent 用了哪个 Skill、生成了什么、下载了什么。

### 隔离

- [ ] 每个任务在独立容器/K8s Job 中执行；非 root、只读根、无 Docker socket、无宿主机挂载。
- [ ] 出网白名单；用户技能默认无网络。
- [ ] CPU/内存/磁盘/时长限额；超时杀进程树。
- [ ] 每个任务独立 `DSH_HOME`/工作目录；不共享用户凭据。
- [ ] 对象存储按租户前缀隔离；数据库行级安全。

### 模型与数据

- [ ] LLM 走公司网关或内网私有模型；所有 prompt 出网留痕/审批。
- [ ] 资料入库前做数据分级与脱敏；敏感资料不进 RAG。
- [ ] Embedding 也走内网；不要把敏感文本发给外部 embedding。
- [ ] 记录模型/版本/价格；成本估算定期校准。
- [ ] 生成内容人工复核后才能对外使用（尤其 PPT/文档）。

### 应用

- [ ] 关闭默认演示模式；确认 `AGENT_DEMO_MODE=false`。
- [ ] 设置强 `AGENT_API_TOKEN`（或改用 SSO）；不要把 token 放 URL。
- [ ] 关闭用户技能，除非已接入容器沙箱。
- [ ] HTTPS + 反向代理 + 安全响应头（CSP、HSTS、X-Frame-Options）。
- [ ] 上传类型/大小限制；病毒扫描；内容审核。
- [ ] 数据库备份与恢复演练；日志保留策略；删除请求流程。
- [ ] 依赖漏洞扫描；固定版本；镜像签名。

### 运维

- [ ] PostgreSQL + Redis/Celery 或 Temporal；多 worker。
- [ ] 任务幂等、重试、超时、取消、死信。
- [ ] 监控：任务失败率、模型错误率、token/成本、队列长度、磁盘。
- [ ] 限流：登录、上传、任务创建、SSE 连接。
- [ ] 灰度：先 3~5 个同事试用，收集满意度与错误样本。

## 4. 用户技能容器的参考形态

```yaml
# 伪代码：生产应把 skill 执行放到独立 Job
apiVersion: batch/v1
kind: Job
metadata:
  name: skill-{{ task_id }}
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: skill
          image: registry.internal/agent-skill-runner:fixed
          securityContext:
            runAsNonRoot: true
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            limits: { cpu: "500m", memory: "256Mi", ephemeral-storage: "100Mi" }
          volumeMounts:
            - { name: outputs, mountPath: /outputs }
      volumes:
        - name: outputs
          emptyDir: {}
```

- 不挂载 Docker socket、宿主机目录、用户主目录。
- 网络策略：默认拒绝；需要外部数据时走受控代理。
- 只允许白名单依赖；镜像固定 digest。
- 用户技能上传后先进入「待审核」，人工通过后才可执行。

## 5. 数据保留与删除

- 当前：任务删除会删数据库行（级联事件/评审/产物/用量）和任务目录；资料删除会删 chunks 与目录。
- 生产建议：
  - 明确日志/产物的保留期限（如 30/90 天）。
  - 提供用户自助删除与管理员批量清理。
  - 备份中的数据也要按保留策略清理。
  - 导出/删除需审计。

## 6. 合规提示

- 方案第十四章已提醒：OpenAI / Anthropic 等服务条款可能禁止用其输出训练竞争性模型。本 MVP 不包含蒸馏训练；若未来做，请先确认供应商条款与公司合规要求。
- 接入公司数据前，确认：哪些资料允许进 RAG、是否允许发到外部 LLM、生成内容是否需要人工复核、是否需要留痕。
