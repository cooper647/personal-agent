from __future__ import annotations

import re
from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._coding import iter_files
from app.skills.builtin._common import artifact, safe_stem, unique_path

RULES: list[tuple[str, str, str, str]] = [
    ("高", r"\beval\s*\(", "eval() 会执行任意表达式", "改用显式解析或白名单。"),
    ("高", r"\bexec\s*\(", "exec() 会执行任意代码", "移除动态执行；必须使用时做严格白名单。"),
    ("高", r"shell\s*=\s*True", "shell=True 可能被命令注入", "使用参数列表，避免拼接用户输入。"),
    ("高", r"\bos\.system\s*\(", "os.system 可能被命令注入", "改用 subprocess 参数列表。"),
    ("高", r"\bpickle\.loads?\s*\(", "pickle 反序列化可执行任意代码", "改用 JSON 或受控格式。"),
    ("高", r"\byaml\.load\s*\(", "yaml.load 可能执行任意对象", "改用 yaml.safe_load。"),
    ("中", r"verify\s*=\s*False", "关闭 TLS 校验", "生产环境保持证书校验。"),
    ("中", r"allow_origins\s*=\s*\[.*['\"]\*['\"]", "CORS 允许所有来源", "按白名单配置来源。"),
    ("中", r"debug\s*=\s*True", "调试模式可能泄露信息", "生产关闭 debug。"),
    (
        "高",
        r"(?i)\b(api[_-]?key|apikey|secret|password|passwd|token|access[_-]?key)\s*=\s*['\"][^'\"]{6,}['\"]",
        "疑似硬编码密钥",
        "移到环境变量/密钥管理，并轮换已暴露的值。",
    ),
]


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名项目")
    findings: list[str] = []
    for path, _language, content, lines in iter_files(draft):
        for severity, pattern, issue, fix in RULES:
            regex = re.compile(pattern)
            for line_no, line in enumerate(lines, start=1):
                if regex.search(line):
                    snippet = line.strip().replace("|", "\\|")[:180]
                    findings.append(
                        f"| {severity} | `{path}` | {line_no} | {issue} | `{snippet}` | {fix} |"
                    )
    lines = [f"# 安全审查：{title}", "", "## 发现", ""]
    if findings:
        lines += [
            "| 风险 | 文件 | 行 | 问题 | 片段 | 建议 |",
            "|---|---|---:|---|---|---|",
            *findings,
        ]
    else:
        lines += ["未发现明显的自动检查项。仍需人工检查认证、授权、输入校验和依赖漏洞。"]
    lines += [
        "",
        "## 说明",
        "",
        "- 以上为启发式静态扫描，可能漏报/误报，不能替代专业安全审计。",
        "- 发布前请检查：认证/授权、输入校验、密钥管理、依赖漏洞、日志脱敏、错误信息。",
        "- 如果发现真实密钥，请立即轮换，而不是只删除代码。",
    ]
    path = unique_path(ctx.outputs, f"安全审查-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="security",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
