from __future__ import annotations

from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._coding import find_lines, iter_files, python_functions
from app.skills.builtin._common import artifact, safe_stem, unique_path


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名项目")
    summary = str(draft.get("summary") or "")
    files = list(iter_files(draft))
    findings: list[str] = []
    file_rows: list[str] = []
    for path, language, content, lines in files:
        todo = find_lines(content, r"\b(TODO|FIXME|XXX)\b")
        bare_except = find_lines(content, r"^\s*except\s*:")
        debug_print = find_lines(content, r"\bprint\(")
        long_functions = [
            (name, start, length)
            for name, start, length in python_functions(content)
            if length > 50
        ]
        file_rows.append(
            f"| {path} | {language or '-'} | {len(lines)} | {len(todo)} | {len(bare_except)} | {len(debug_print)} |"
        )
        if bare_except:
            findings.append(
                f"- 中：`{path}` 存在裸 `except:`（第 {', '.join(str(item[0]) for item in bare_except[:5])} 行），会吞掉异常。"
            )
        if debug_print:
            findings.append(
                f"- 低：`{path}` 有 `print()` 调试输出（第 {', '.join(str(item[0]) for item in debug_print[:5])} 行）。"
            )
        if todo:
            findings.append(
                f"- 低：`{path}` 有 TODO/FIXME（第 {', '.join(str(item[0]) for item in todo[:5])} 行）。"
            )
        for name, start, length in long_functions:
            findings.append(f"- 中：`{path}` 的函数 `{name}` 约 {length} 行，建议拆分。")
    if not draft.get("tests"):
        findings.append("- 高：草稿没有列出任何测试；需要补充正常、边界和错误路径。")
    if not files:
        findings.append("- 高：草稿没有文件内容，无法评审。")

    lines = [f"# 代码评审：{title}", ""]
    if summary:
        lines += [summary, ""]
    lines += ["## 文件概览", "", "| 文件 | 语言 | 行数 | TODO | 裸 except | print |", "|---|---|---:|---:|---:|---:|"]
    lines += file_rows or ["| （无） | - | 0 | 0 | 0 | 0 |"]
    lines += ["", "## 发现", ""]
    lines += findings or ["- 未发现明显的自动检查项；仍需人工检查逻辑、边界与安全。"]
    lines += ["", "## 测试与验收", ""]
    if draft.get("tests"):
        for item in draft["tests"]:
            lines.append(f"- {item}")
    else:
        lines.append("- 需要补充测试计划。")
    if draft.get("run_command"):
        lines += ["", "运行命令：", "", "```bash", str(draft["run_command"]), "```"]
    lines += ["", "> 说明：以上为启发式扫描，不能替代人工代码评审。"]

    path = unique_path(ctx.outputs, f"代码评审-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="review",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
