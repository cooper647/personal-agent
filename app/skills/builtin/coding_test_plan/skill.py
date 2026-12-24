from __future__ import annotations

import re
from typing import Any

from app.skills.base import SkillContext
from app.skills.builtin._coding import iter_files, python_functions
from app.skills.builtin._common import artifact, safe_stem, unique_path


def run(draft: dict[str, Any], ctx: SkillContext) -> list[dict[str, Any]]:
    title = str(draft.get("title") or "未命名项目")
    tests = [str(item) for item in (draft.get("tests") or [])]
    files = list(iter_files(draft))
    functions: list[str] = []
    classes: list[str] = []
    for _path, _language, content, _lines in files:
        functions.extend(name for name, _start, _length in python_functions(content))
        classes.extend(re.findall(r"^\s*class\s+(\w+)", content, flags=re.MULTILINE))
    unique_functions = list(dict.fromkeys(functions))
    unique_classes = list(dict.fromkeys(classes))

    lines = [f"# 测试计划：{title}", "", "## 范围", ""]
    lines.append(f"- 文件数：{len(files)}")
    lines.append(f"- 识别到的函数：{len(unique_functions)}")
    lines.append(f"- 识别到的类：{len(unique_classes)}")
    lines += ["", "## 已声明的测试点", ""]
    lines += [f"- {item}" for item in tests] or ["- 草稿未声明测试点，需要补充。"]
    lines += ["", "## 测试矩阵", "", "| 层级 | 目标 | 建议用例 |", "|---|---|---|"]
    for name in unique_functions[:20]:
        lines.append(f"| 单元 | `{name}` | 正常输入、空输入、边界值、异常路径 |")
    for name in unique_classes[:10]:
        lines.append(f"| 单元 | `{name}` | 构造、状态变化、错误状态 |")
    lines.append("| 集成 | 模块/接口 | 端到端主路径、依赖失败、超时/重试 |")
    lines.append("| 回归 | 关键路径 | 上次缺陷、兼容性、权限/安全边界 |")
    lines += ["", "## 边界与错误路径", ""]
    lines += [
        "- 空值、空集合、超大输入、非法格式。",
        "- 网络失败、超时、重试、降级。",
        "- 权限不足、未登录、越权、路径穿越、注入。",
        "- 并发/重复提交/幂等（如果适用）。",
    ]
    lines += ["", "## 验收标准", ""]
    lines += [
        "- 所有测试通过，且测试能在干净环境复现。",
        "- 关键路径有自动化测试，不只靠手工验证。",
        "- 失败时能看到明确错误信息，不吞异常。",
    ]
    if draft.get("run_command"):
        lines += ["", "## 运行命令", "", "```bash", str(draft["run_command"]), "```"]

    path = unique_path(ctx.outputs, f"测试计划-{safe_stem(title)}", ".md")
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return [
        artifact(
            path,
            kind="test_plan",
            mime="text/markdown",
            preview="\n".join(lines[:20])[:1800],
        )
    ]
