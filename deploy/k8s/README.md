# Kubernetes 部署

```bash
# 1. 构建并推送镜像
docker build -t registry.internal/agent-platform:0.2.0 .
docker push registry.internal/agent-platform:0.2.0

# 2. 修改 all-in-one.yaml 里的镜像地址和 Secret
kubectl apply -f deploy/k8s/all-in-one.yaml

# 3. 查看状态
kubectl -n agent-platform get pods,svc,pvc
kubectl -n agent-platform logs deploy/agent-platform
```

## 说明

- 当前清单是**单副本**：SQLite + 进程内线程池 + 本地文件，不能横向扩容。
- 多副本前先完成：PostgreSQL、Redis/Celery（或 Temporal）、对象存储、共享限流器。
- 首次创建团队管理员：
  - 直接使用 `AGENT_API_TOKEN`（Secret 中设置）作为管理员令牌；或
  - `kubectl exec` 进入 Pod 执行 `python scripts/create_user.py --name 管理员 --role admin`。
- 若没有配置任何 LLM Key，服务仍会以 Mock 演示模式启动。
- 数据在 PVC 的 `/app/data`；升级前请备份。
