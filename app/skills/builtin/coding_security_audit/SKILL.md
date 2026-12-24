---
name: coding_security_audit
description: 对 Coding 草稿做启发式安全审查（eval/exec、shell、反序列化、硬编码密钥、CORS 等）。
scenes: [coding]
role: extension
triggers: [安全, 审计, 漏洞, security, 越权, 注入, 密钥, 合规]
version: 1.0.0
source: builtin
---

# 安全审查扩展

输入是 Coding 场景的草稿 JSON。不要改写代码包；额外生成一份 `安全审查-*.md`：

- 扫描明显危险模式：`eval` / `exec`、`shell=True`、`os.system`、`pickle.loads`、不安全的 `yaml.load`、`verify=False`、硬编码密钥、CORS 全开等；
- 按高风险 / 中风险 / 低风险列出文件、行号、代码片段与修复建议；
- 明确说明这是启发式扫描，不能替代专业安全审计；
- 不要虚构漏洞。

参考 `cloudflare/security-audit-skill`（MIT）。
