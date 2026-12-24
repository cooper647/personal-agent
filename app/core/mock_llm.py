"""Deterministic offline LLM.

The mock is a first-class citizen: it lets the whole platform (routing,
review loop, skills, artifacts, UI, tests) run without an API key.  It returns
the same JSON contracts that real models are instructed to return.
"""
from __future__ import annotations

import json
import re
from typing import Any

from app.core.routing_rules import heuristic_route


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, int(len(str(text)) / 1.7) + 1)


def _first_clause(text: str) -> str:
    return re.split(r"[，,。；;\n]", text.strip())[0].strip()


def derive_title(prompt: str, scene: str = "general") -> str:
    text = _first_clause(prompt)
    text = re.sub(r"^(请你?|帮我|帮忙|麻烦你?|给我|我想|我要|需要|请)+", "", text)
    text = re.sub(
        r"^(做|制作|生成|写|撰写|创作|设计|整理|输出|准备|规划|制定|起草)"
        r"(一份|一个|一篇|一套|个|份|篇|套)?",
        "",
        text,
    )
    text = re.sub(r"^关于", "", text).strip()
    text = re.sub(
        r"^为(.+?)(?:制作|做|写|撰写|生成|设计|整理|准备|输出|规划|制定|起草)"
        r"(?:一份|一个|一篇|一套|个|份|篇|套)?",
        r"\1",
        text,
    ).strip()
    text = re.sub(r"^把(.+?)(?:整理成|汇总成|做成|变成|生成|制作成|改写成).*$", r"\1", text).strip()
    text = re.sub(r"的?(?:\d+\s*页)?\s*(?:PPT|ppt|演示文稿|幻灯片|Word|word|文档|报告|Excel|excel|表格)\s*$", "", text).strip()
    text = re.sub(r"的?[一二三四五六七八九十\d]+场分镜\s*$", "", text).strip()
    text = re.sub(r"^(?:用|使用)\s*[A-Za-z+#.]+\s*", "", text).strip()
    text = re.sub(r"的+$", "", text).strip()
    text = text.strip("：:，,。.、 ")
    if not text:
        if scene == "office":
            return "办公交付物"
        if scene == "aigc":
            return "短剧分镜方案"
        if scene == "coding":
            return "代码实现方案"
        return "任务交付"
    return text[:28]


def _agent_decision(
    messages: list[dict[str, Any]],
    prompt: str,
    meta: dict[str, Any],
) -> dict[str, Any]:
    """Small deterministic tool-using agent for demo/test mode."""
    tool_result = any(
        str(message.get("content", "")).startswith("工具返回：")
        for message in messages
        if message.get("role") == "user"
    )
    if tool_result:
        return {
            "final": (
                "（演示模式）工具已执行。真实模型会在这里基于工具结果给出完整回答；"
                "如果刚才生成了文件，下载链接会列在回答末尾。"
            )
        }
    lower = prompt.lower()
    if meta.get("web_search") and any(
        word in prompt for word in ("搜索", "搜一下", "查一下", "联网", "最新", "新闻")
    ):
        return {"tool": "web_search", "arguments": {"query": prompt}}
    if meta.get("workspace") and any(
        word in prompt for word in ("工作区", "列出文件", "查看目录", "读取文件")
    ):
        return {"tool": "workspace_list", "arguments": {"path": "."}}
    office_words = (
        "word", "docx", "ppt", "pptx", "excel", "xlsx", "文档", "幻灯片", "表格", "报告", "配图",
    )
    if any(word in lower for word in office_words) and any(
        word in prompt for word in ("生成", "制作", "做一份", "写一份", "导出", "整理成")
    ):
        if (
            "html" in lower
            or "网页ppt" in lower
            or "网页 ppt" in lower
            or "归藏" in prompt
            or "guizang" in lower
        ):
            kind = "html"
        else:
            kind = "pptx" if ("ppt" in lower or "幻灯片" in prompt) else (
                "xlsx" if ("excel" in lower or "表格" in prompt) else "docx"
            )
        title = derive_title(prompt, "office")
        sections: list[dict[str, Any]] = [
            {
                "heading": "概述",
                "paragraphs": [prompt[:500]],
                "bullets": [],
            },
            {
                "heading": "要点",
                "paragraphs": [],
                "bullets": ["演示模式生成的占位内容", "连接真实模型后会替换为实际内容"],
            },
        ]
        if kind == "xlsx":
            sections.append(
                {
                    "heading": "数据表",
                    "paragraphs": [],
                    "bullets": [],
                    "table": {
                        "headers": ["项目", "内容"],
                        "rows": [["标题", title], ["说明", "演示模式生成"]],
                    },
                }
            )
        if any(word in prompt for word in ("配图", "图片", "插图", "封面图", "带图", "图文")):
            for section in sections[:2]:
                section["image"] = {
                    "query": f"{title} 配图",
                    "caption": "演示模式图片",
                }
        return {
            "tool": "office_generate",
            "arguments": {
                "kind": kind,
                "title": title,
                "subtitle": "演示模式生成",
                "summary": "这是演示模式下的文件生成示例。",
                "style": "swiss" if ("瑞士" in prompt or "swiss" in lower) else "magazine",
                "sections": sections,
            },
        }
    return {
        "final": (
            "（演示模式）我现在没有连接真实模型。"
            f"你刚才说：{prompt[:160]}。"
            "请在「设置」里配置模型 API 后再问我一次。"
        )
    }


def _audience(meta: dict[str, Any]) -> str:
    audience = (meta.get("audience") or "").strip()
    return audience or "项目相关方"


def _knowledge_section(meta: dict[str, Any]) -> list[dict[str, Any]]:
    knowledge = meta.get("knowledge") or []
    if not knowledge:
        return []
    paragraphs = []
    bullets = []
    for i, item in enumerate(knowledge, 1):
        title = item.get("title") or "资料"
        content = (item.get("content") or "").strip().replace("\n", " ")
        paragraphs.append(f"[{i}] 《{title}》：{content[:180]}")
        bullets.append(f"《{title}》：{content[:72]}…")
    return [
        {
            "heading": "参考资料与引用",
            "paragraphs": paragraphs,
            "bullets": bullets,
        }
    ]


def _weekly_sections() -> list[dict[str, Any]]:
    return [
        {
            "heading": "本周关键进展",
            "paragraphs": [
                "本周团队围绕续约、增购与交付三条主线推进：完成 3 家重点客户的季度复盘，新增 2 个增购机会，并交付 1 个跨部门专项。"
                "整体节奏符合预期，但部分客户在上线阶段仍存在数据对接延迟。",
            ],
            "bullets": [
                "完成 3 家重点客户季度复盘，识别 2 个增购机会",
                "跨部门专项按期交付，进入验收阶段",
                "新客户上线周期缩短 2 天",
            ],
        },
        {
            "heading": "核心数据",
            "paragraphs": ["以下为本周关键指标快照，数据口径与月度经营报表保持一致。"],
            "bullets": ["续约率 92%，环比 +3pt", "NPS 47，环比 +4", "平均响应时长 2.4h，环比 -18%"],
            "table": {
                "headers": ["指标", "本周", "上周", "变化"],
                "rows": [
                    ["续约率", "92%", "89%", "+3pt"],
                    ["NPS", "47", "43", "+4"],
                    ["平均响应时长", "2.4h", "2.9h", "-18%"],
                    ["新增增购机会", "2", "1", "+1"],
                ],
            },
        },
        {
            "heading": "问题与风险",
            "paragraphs": ["当前最需要关注的是数据对接周期和重点客户内部决策链变化。"],
            "bullets": [
                "2 家客户的数据对接依赖其 IT 排期，存在延期风险",
                "重点客户决策人变更，需要重新对齐价值主张",
                "交付资源在月底可能紧张，需提前锁定排期",
            ],
        },
        {
            "heading": "下周计划",
            "paragraphs": ["下周聚焦风险闭环、增购推进和交付验收。"],
            "bullets": ["完成 2 家客户数据对接", "输出增购方案初稿", "完成专项验收"],
            "table": {
                "headers": ["事项", "负责人", "截止时间", "预期结果"],
                "rows": [
                    ["数据对接", "张宁", "周三", "接口联调通过"],
                    ["增购方案", "李可", "周四", "方案评审"],
                    ["专项验收", "王然", "周五", "验收签字"],
                ],
            },
        },
        {
            "heading": "需要协同",
            "paragraphs": ["请产品、交付与销售团队在以下事项上给予支持。"],
            "bullets": ["产品：确认新功能上线窗口", "交付：预留月底实施资源", "销售：同步客户决策链变化"],
        },
    ]


def _market_sections() -> list[dict[str, Any]]:
    return [
        {
            "heading": "市场窗口：为什么是现在",
            "paragraphs": [
                "全球电动车渗透率持续提升，海外经销商正在寻找兼具产品力、交付确定性和本地化支持的合作伙伴。"
                "中国新能源产业链在成本、迭代速度和补能方案上形成了阶段性优势，但单纯出口产品已不足以建立长期壁垒。",
            ],
            "bullets": [
                "全球电动车渗透率持续提升，海外渠道进入补库存与换品牌窗口",
                "中国供应链在成本、迭代速度与补能方案上具备阶段性优势",
                "经销商从“卖车”转向“经营用户”，需要更完整的本地化支持",
            ],
        },
        {
            "heading": "目标市场分层",
            "paragraphs": ["建议按市场成熟度、渠道结构和政策窗口进行分层，而不是平均投入。"],
            "bullets": [
                "第一梯队：渠道成熟、政策稳定的重点市场，优先做深",
                "第二梯队：增长快但服务网络薄弱，采用轻资产合作",
                "第三梯队：政策不确定市场，先以试销和品牌合作验证",
            ],
            "table": {
                "headers": ["市场", "渠道特征", "切入策略", "优先级"],
                "rows": [
                    ["A 类市场", "成熟经销体系", "标杆经销商 + 本地服务", "P0"],
                    ["B 类市场", "增长快、服务弱", "轻资产合作 + 培训赋能", "P1"],
                    ["C 类市场", "政策不确定", "试销 + 品牌联名", "P2"],
                ],
            },
        },
        {
            "heading": "经销商价值主张",
            "paragraphs": ["经销商最关心的不是价格本身，而是周转效率、售后确定性和用户运营能力。"],
            "bullets": [
                "更快的库存周转：小批量、多频次、可预测的补货节奏",
                "更低的售后不确定性：备件前置、远程诊断与培训认证",
                "更高的用户价值：金融、充电与会员运营的组合方案",
            ],
        },
        {
            "heading": "产品与本地化策略",
            "paragraphs": ["产品策略应围绕法规适配、补能生态和区域用户偏好展开，避免把国内配置直接平移。"],
            "bullets": [
                "法规适配：安全、排放、数据合规前置验证",
                "补能生态：与本地充电运营商合作，提供家庭与公共补能方案",
                "区域偏好：右舵、耐高温、长质保等配置按市场分级",
            ],
        },
        {
            "heading": "渠道与合作伙伴路径",
            "paragraphs": ["建议采用“标杆经销商 + 区域服务商 + 本地运营团队”的组合，而不是单点铺开。"],
            "bullets": [
                "首年锁定 3-5 家标杆经销商，形成可复制样板",
                "与本地服务商共建备件与维修网络",
                "本地团队负责培训、市场与用户运营",
            ],
        },
        {
            "heading": "90 天落地路线图",
            "paragraphs": ["用 90 天完成从签约到首店运营的闭环，每个阶段都有明确的验收标准。"],
            "bullets": ["0-30 天：完成市场与合规验证", "31-60 天：签约标杆经销商并培训", "61-90 天：首店运营与数据复盘"],
            "table": {
                "headers": ["阶段", "关键动作", "负责人", "验收标准"],
                "rows": [
                    ["0-30 天", "法规与渠道尽调", "市场负责人", "准入清单与候选经销商名单"],
                    ["31-60 天", "签约与培训", "渠道负责人", "首批订单 + 认证通过"],
                    ["61-90 天", "首店运营", "运营负责人", "首店开业 + 周度数据看板"],
                ],
            },
        },
        {
            "heading": "投入与回报测算",
            "paragraphs": ["建议按“轻投入验证、达标后加码”的方式控制风险。"],
            "bullets": [
                "首年投入集中在渠道认证、备件前置与本地培训",
                "以单店周转和售后成本作为核心回报指标",
                "设置 90 天止损线与 6 个月加码线",
            ],
            "table": {
                "headers": ["投入项", "首年预算", "回报指标", "目标值"],
                "rows": [
                    ["渠道认证与培训", "中等", "认证经销商数", "3-5 家"],
                    ["备件与售后", "中等", "一次修复率", "≥90%"],
                    ["本地市场", "中低", "单店月均周转", "≥2.5 次"],
                ],
            },
        },
        {
            "heading": "风险与应对",
            "paragraphs": ["主要风险来自政策、渠道能力和服务网络，需要提前设置触发条件。"],
            "bullets": [
                "政策风险：建立准入清单，按季度复核",
                "渠道风险：先小批量验证，再扩大授权",
                "服务风险：备件前置 + 远程诊断 + 本地培训",
            ],
        },
        {
            "heading": "下一步行动",
            "paragraphs": ["建议在本月内完成三项决策，为 90 天计划启动做准备。"],
            "bullets": [
                "确定首批 2 个目标市场与 3 家候选经销商",
                "完成法规与准入清单",
                "锁定本地服务合作伙伴",
            ],
        },
    ]


def _generic_sections() -> list[dict[str, Any]]:
    return [
        {
            "heading": "背景与目标",
            "paragraphs": [
                "当前任务需要把分散的信息收敛成一套可执行的方案。核心目标是在有限资源下明确优先级、责任人和验收标准，"
                "并让相关方对下一步行动形成一致预期。",
            ],
            "bullets": ["明确问题边界与成功标准", "对齐关键相关方与资源约束", "形成可执行的下一步行动"],
        },
        {
            "heading": "核心洞察",
            "paragraphs": ["从现有信息看，真正的瓶颈不在单点能力，而在目标、流程和反馈机制之间缺少闭环。"],
            "bullets": ["目标需要可量化", "流程需要明确负责人", "反馈需要进入下一轮决策"],
        },
        {
            "heading": "方案设计",
            "paragraphs": ["建议采用“小步验证 + 快速复盘”的方式推进，先解决最关键的一段流程，再逐步扩展。"],
            "bullets": ["先做最小可行版本", "用数据验证假设", "达标后再扩大投入"],
        },
        {
            "heading": "实施路径",
            "paragraphs": ["将实施拆分为验证、试点和推广三个阶段，每个阶段设置明确的门槛。"],
            "bullets": ["验证阶段：确认问题与方案可行", "试点阶段：小范围跑通闭环", "推广阶段：标准化并扩大范围"],
            "table": {
                "headers": ["阶段", "关键动作", "周期", "验收标准"],
                "rows": [
                    ["验证", "访谈与数据核查", "2 周", "问题清单与基线数据"],
                    ["试点", "小范围执行", "4 周", "核心指标改善"],
                    ["推广", "标准化复制", "6 周", "覆盖目标范围"],
                ],
            },
        },
        {
            "heading": "资源与投入",
            "paragraphs": ["投入应集中在最关键的两到三个环节，避免平均用力。"],
            "bullets": ["明确预算与人力上限", "优先保障关键路径", "设置阶段性止损线"],
        },
        {
            "heading": "风险与应对",
            "paragraphs": ["主要风险包括目标漂移、执行资源不足和反馈滞后。"],
            "bullets": ["目标漂移：设置周度检查点", "资源不足：提前锁定关键角色", "反馈滞后：建立轻量数据看板"],
        },
        {
            "heading": "预期收益",
            "paragraphs": ["如果按上述路径推进，预计在一个季度内形成可验证的改善，并为后续扩展提供数据基础。"],
            "bullets": ["关键流程效率提升", "决策依据更清晰", "形成可复用的方法资产"],
        },
    ]


def _office_draft(prompt: str, meta: dict[str, Any], round_no: int) -> dict[str, Any]:
    title = derive_title(prompt, "office")
    fmt = (meta.get("format_hint") or "").lower()
    if fmt not in {"pptx", "docx", "xlsx", "html"}:
        low = prompt.lower()
        if (
            "html" in low
            or "网页ppt" in low
            or "网页 ppt" in low
            or "归藏" in prompt
            or "guizang" in low
        ):
            fmt = "html"
        elif "ppt" in low or "演示" in prompt or "幻灯片" in prompt or "路演" in prompt:
            fmt = "pptx"
        elif "excel" in low or "表格" in prompt or "xlsx" in low:
            fmt = "xlsx"
        else:
            fmt = "docx"
    if "周报" in prompt or "日报" in prompt or "月报" in prompt:
        sections = _weekly_sections()
        title = title if "周报" in title else title + "周报"
        subtitle = "团队周度经营快照"
    elif any(k in prompt for k in ("出海", "市场", "竞品", "渠道", "增长", "经销商")):
        sections = _market_sections()
        subtitle = f"面向{_audience(meta)}的市场与落地建议"
    else:
        sections = _generic_sections()
        subtitle = f"面向{_audience(meta)}的执行方案"

    sections = [dict(s) for s in sections]
    sections.extend(_knowledge_section(meta))
    if any(word in prompt for word in ("配图", "图片", "插图", "封面图", "带图", "图文")):
        for section in sections[:2]:
            section["image"] = {
                "query": f"{title} 配图",
                "caption": "演示模式图片",
            }
    if round_no >= 1:
        sections.append(
            {
                "heading": "评审修订：落地保障",
                "paragraphs": [
                    "本版根据评审意见补充了量化目标、责任人和里程碑，并把关键假设显式写出，便于评审与执行对齐。",
                    "建议在启动会上确认三个数字：首期预算上限、关键里程碑日期和验收指标基线。",
                ],
                "bullets": [
                    "每个里程碑指定唯一负责人和验收标准",
                    "用周度看板跟踪目标、预算与风险",
                    "关键假设在启动会上一一确认",
                ],
                "table": {
                    "headers": ["保障机制", "负责人", "频率", "输出"],
                    "rows": [
                        ["里程碑复盘", "项目负责人", "每周", "进度与风险清单"],
                        ["预算看板", "财务/运营", "每两周", "预算与回报跟踪"],
                        ["验收评审", "业务负责人", "阶段结束", "验收结论"],
                    ],
                },
            }
        )
    return {
        "title": title,
        "subtitle": subtitle,
        "format": fmt,
        "summary": (
            f"本交付围绕“{title}”展开，先给出关键判断，再拆解为可执行的路径、责任与验收标准。"
            "内容可直接用于汇报或继续编辑。"
        ),
        "sections": sections,
        "brand_color": meta.get("brand_color") or "#C8452D",
        "generated_by": "mock",
    }


def _aigc_draft(prompt: str, meta: dict[str, Any], round_no: int) -> dict[str, Any]:
    title = derive_title(prompt, "aigc")
    theme_match = re.search(r"主题(?:是|为|：|:)?\s*[“\"'‘]([^”\"'’]{2,30})[”\"'’]", prompt)
    if theme_match:
        title = theme_match.group(1).strip()
    if title in {"任务交付", "短剧分镜方案"}:
        title = "被遗忘的顾客"
    logline = "深夜便利店里，一位只在零点出现的顾客，让夜班店员开始怀疑自己的记忆。"
    if "被遗忘" not in prompt and "便利店" not in prompt:
        logline = f"围绕“{title}”展开：一次看似偶然的相遇，逐步揭开被隐藏的真相。"
    characters = [
        {
            "name": "林小满",
            "role": "夜班店员",
            "appearance": "二十多岁，宽松卫衣，眼下有淡淡黑眼圈，手指总在无意识地敲柜台。",
            "motivation": "想弄清那位顾客是谁，也想知道自己为什么记得他。",
        },
        {
            "name": "顾先生",
            "role": "被遗忘的顾客",
            "appearance": "四十岁上下，深色风衣，衣服干燥得不像刚淋过雨，左手戴着一块停摆的表。",
            "motivation": "寻找一个只有林小满还记得的约定。",
        },
        {
            "name": "周姐",
            "role": "店长",
            "appearance": "四十多岁，短发，做事利落，对夜班的事总是欲言又止。",
            "motivation": "保护店里的人，也守住一个旧秘密。",
        },
    ]
    scenes = [
        {
            "scene_no": 1,
            "location": "便利店 · 夜班柜台",
            "time": "凌晨 00:07",
            "summary": "雨夜，林小满在监控画面里看到一个没有影子的人。",
            "shots": [
                {
                    "shot_no": "1-1",
                    "duration": "4s",
                    "visual": "俯拍雨夜便利店，玻璃门外霓虹倒影，林小满趴在柜台上打盹。",
                    "dialogue": "（环境声）雨声、冰柜嗡鸣。",
                    "camera": "缓慢推近，浅景深。",
                },
                {
                    "shot_no": "1-2",
                    "duration": "3s",
                    "visual": "监控屏幕亮起，门口站着一个深色风衣男人，脚下的地面上没有影子。",
                    "dialogue": "林小满（画外）：又是他。",
                    "camera": "屏幕特写，轻微手持晃动。",
                },
                {
                    "shot_no": "1-3",
                    "duration": "5s",
                    "visual": "风衣男人推门而入，风铃没有响；林小满抬头，视线落在他的停摆手表上。",
                    "dialogue": "顾先生：你还在等我？",
                    "camera": "中景转特写，焦点从门口移到手表。",
                },
            ],
        },
        {
            "scene_no": 2,
            "location": "便利店 · 货架区",
            "time": "凌晨 00:15",
            "summary": "顾先生只买一盒过期牛奶，林小满发现收银小票上的日期不对。",
            "shots": [
                {
                    "shot_no": "2-1",
                    "duration": "4s",
                    "visual": "顾先生从货架最深处拿出一盒牛奶，标签上的日期是五年前。",
                    "dialogue": "顾先生：还是这个牌子。",
                    "camera": "跟随镜头，货架形成纵深。",
                },
                {
                    "shot_no": "2-2",
                    "duration": "4s",
                    "visual": "收银台，小票打印出来，日期显示为今天，但时间停在 00:07。",
                    "dialogue": "林小满：您……每天都来？",
                    "camera": "小票特写，镜头轻微旋转。",
                },
                {
                    "shot_no": "2-3",
                    "duration": "5s",
                    "visual": "顾先生抬头看向监控，监控里的他正背对镜头站着。",
                    "dialogue": "顾先生：不是每天。是你每次忘掉以后。",
                    "camera": "正反打，最后定格在监控画面。",
                },
            ],
        },
        {
            "scene_no": 3,
            "location": "便利店 · 后仓",
            "time": "凌晨 00:30",
            "summary": "林小满在后仓找到一张五年前的员工合影，照片里的顾先生站在她身边。",
            "shots": [
                {
                    "shot_no": "3-1",
                    "duration": "5s",
                    "visual": "林小满推开后仓门，纸箱堆叠，墙上贴着一张泛黄的员工合影。",
                    "dialogue": "（环境声）灯管闪烁。",
                    "camera": "手持跟拍，呼吸感。",
                },
                {
                    "shot_no": "3-2",
                    "duration": "4s",
                    "visual": "照片特写：年轻的林小满与顾先生并肩站着，日期是五年前。",
                    "dialogue": "林小满（轻声）：我为什么在这里？",
                    "camera": "极特写，焦点在照片日期。",
                },
                {
                    "shot_no": "3-3",
                    "duration": "6s",
                    "visual": "顾先生站在门口，背后是亮着灯的货架；林小满回头，眼里有泪。",
                    "dialogue": "顾先生：这次，别忘。",
                    "camera": "双人中景，缓慢拉远。",
                },
            ],
        },
    ]
    prompts = [
        "电影感都市悬疑短剧，深夜便利店，雨夜霓虹倒影，夜班店员与神秘风衣男人，冷青色主调，红色便利店招牌，35mm 胶片颗粒，浅景深，16:9",
        "便利店监控视角，画面略带噪点，风衣男人站在门口，地面没有影子，时间码 00:07，悬疑氛围",
        "泛黄的员工合影，五年前的便利店后仓，年轻店员与中年男人并肩，细节真实，低饱和暖色，电影道具质感",
    ]
    production_notes = [
        "全片围绕一个便利店与一个后仓拍摄，控制场景数量以降低制作成本。",
        "顾先生的深色风衣、停摆手表和林小满的卫衣是三个连续性锚点。",
        "每个镜头控制在 3-6 秒，保证竖屏/横屏剪辑都能成立。",
    ]
    if round_no >= 1:
        production_notes.extend(
            [
                "角色一致性锚点：顾先生始终无影子、手表停在 00:07；林小满卫衣左袖有咖啡渍。",
                "第 3 场结尾预留 2 秒静默，给下一集钩子留出剪辑空间。",
            ]
        )
    return {
        "title": title,
        "logline": logline,
        "theme": "记忆、孤独与选择",
        "characters": characters,
        "scenes": scenes,
        "prompts": prompts,
        "production_notes": production_notes,
        "generated_by": "mock",
    }


def _fastapi_files() -> list[dict[str, str]]:
    main_py = '''from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Task Service")


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    done: bool = False


class TaskOut(TaskIn):
    id: int


_TASKS: dict[int, TaskOut] = {}
_next_id = 1


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tasks")
def list_tasks() -> list[TaskOut]:
    return list(_TASKS.values())


@app.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(payload: TaskIn) -> TaskOut:
    global _next_id
    task = TaskOut(id=_next_id, **payload.model_dump())
    _TASKS[task.id] = task
    _next_id += 1
    return task


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int) -> None:
    if task_id not in _TASKS:
        raise HTTPException(status_code=404, detail="task not found")
    del _TASKS[task_id]
'''
    tests_py = '''from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_list_and_delete_task() -> None:
    created = client.post("/tasks", json={"title": "写周报"})
    assert created.status_code == 201
    task = created.json()
    assert task["id"] >= 1
    assert task["title"] == "写周报"

    listed = client.get("/tasks")
    assert any(item["id"] == task["id"] for item in listed.json())

    deleted = client.delete(f"/tasks/{task['id']}")
    assert deleted.status_code == 204
'''
    readme = '''# Task Service

一个最小的 FastAPI 任务服务，包含 `/health` 与 `/tasks` 接口。

## 运行

```bash
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

打开 http://127.0.0.1:8000/docs 查看接口文档。

## 测试

```bash
python -m pytest -q
```
'''
    requirements = '''fastapi>=0.110
uvicorn>=0.29
pytest>=8.0
httpx>=0.27
'''
    return [
        {"path": "app/main.py", "language": "python", "content": main_py},
        {"path": "tests/test_main.py", "language": "python", "content": tests_py},
        {"path": "README.md", "language": "markdown", "content": readme},
        {"path": "requirements.txt", "language": "text", "content": requirements},
    ]


def _script_files() -> list[dict[str, str]]:
    script = '''import argparse
import csv
import json
from pathlib import Path


def summarize_rows(rows: list[dict[str, str]]) -> dict[str, object]:
    total = len(rows)
    columns = list(rows[0].keys()) if rows else []
    numeric = {}
    for column in columns:
        values = []
        for row in rows:
            try:
                values.append(float(row[column]))
            except (TypeError, ValueError):
                continue
        if values:
            numeric[column] = {
                "count": len(values),
                "sum": round(sum(values), 2),
                "avg": round(sum(values) / len(values), 2),
            }
    return {"rows": total, "columns": columns, "numeric": numeric}


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize a CSV file")
    parser.add_argument("input", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    with args.input.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    result = summarize_rows(rows)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"rows: {result['rows']}")
        for name, stats in result["numeric"].items():
            print(f"{name}: sum={stats['sum']} avg={stats['avg']}")


if __name__ == "__main__":
    main()
'''
    tests = '''from scripts.process import summarize_rows


def test_summarize_rows() -> None:
    rows = [
        {"name": "a", "amount": "10"},
        {"name": "b", "amount": "20"},
    ]
    result = summarize_rows(rows)
    assert result["rows"] == 2
    assert result["numeric"]["amount"]["sum"] == 30
'''
    return [
        {"path": "scripts/process.py", "language": "python", "content": script},
        {"path": "tests/test_process.py", "language": "python", "content": tests},
        {"path": "README.md", "language": "markdown", "content": "# CSV Summary Script\n\n```bash\npython scripts/process.py data.csv --json\n```\n"},
        {"path": "requirements.txt", "language": "text", "content": "pytest>=8.0\n"},
    ]


def _scraper_files() -> list[dict[str, str]]:
    scraper = '''import argparse
import json
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


def extract_links(html: str, base_url: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    result = []
    for anchor in soup.find_all("a", href=True):
        text = anchor.get_text(" ", strip=True)
        if text:
            result.append({"text": text, "url": urljoin(base_url, anchor["href"])})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract links from a page")
    parser.add_argument("url")
    args = parser.parse_args()
    response = requests.get(args.url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()
    print(json.dumps(extract_links(response.text, args.url), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
'''
    return [
        {"path": "scraper.py", "language": "python", "content": scraper},
        {"path": "requirements.txt", "language": "text", "content": "requests>=2.31\nbeautifulsoup4>=4.12\n"},
        {"path": "README.md", "language": "markdown", "content": "# Link Scraper\n\n```bash\npython scraper.py https://example.com\n```\n"},
    ]


def _coding_draft(prompt: str, meta: dict[str, Any], round_no: int) -> dict[str, Any]:
    low = prompt.lower()
    if "fastapi" in low or ("接口" in prompt and "脚本" not in prompt) or "api" in low:
        title = "FastAPI 任务服务"
        stack = ["Python 3.11+", "FastAPI", "Pydantic", "pytest"]
        plan = [
            "定义 Task 数据模型与内存存储，明确接口边界",
            "实现 /health、/tasks 的查询、创建与删除接口",
            "补充最小单元测试与运行说明",
        ]
        files = _fastapi_files()
        tests = ["/health 返回 200", "创建任务后可被列表查询", "删除不存在任务返回 404"]
        run_command = "uvicorn app.main:app --reload"
        summary = "一个带 /health 与 /tasks 接口的最小 FastAPI 服务，包含基础测试和 README。"
    elif "爬虫" in prompt or "抓取" in prompt or "网页" in prompt:
        title = "网页链接采集脚本"
        stack = ["Python 3.11+", "requests", "BeautifulSoup4"]
        plan = ["抓取目标页面并校验状态码", "解析页面链接并补全为绝对地址", "输出 JSON 并说明使用限制"]
        files = _scraper_files()
        tests = ["状态码异常时抛出错误", "相对链接被补全为绝对地址"]
        run_command = "python scraper.py https://example.com"
        summary = "一个带命令行入口的网页链接采集脚本，输出 JSON，包含基础使用说明。"
    else:
        title = "CSV 数据汇总脚本"
        stack = ["Python 3.11+", "标准库 csv/json/argparse"]
        plan = ["读取 CSV 并兼容 UTF-8 BOM", "识别数值列并计算 sum/avg", "提供文本与 JSON 两种输出"]
        files = _script_files()
        tests = ["空数据不崩溃", "数值列汇总结果正确"]
        run_command = "python scripts/process.py data.csv --json"
        summary = "一个可复用的 CSV 汇总脚本，支持数值列统计与 JSON 输出。"
    if round_no >= 1:
        files.append(
            {
                "path": "docs/REVIEW_NOTES.md",
                "language": "markdown",
                "content": "# 评审修订说明\n\n- 补充了异常路径与边界条件说明。\n- 明确了运行命令、依赖版本与测试方式。\n- 假设：示例使用内存存储，生产环境需要替换为持久化存储。\n",
            }
        )
        tests.append("异常输入返回清晰错误")
    return {
        "title": title,
        "summary": summary,
        "stack": stack,
        "plan": plan,
        "files": files,
        "tests": tests,
        "run_command": run_command,
        "generated_by": "mock",
    }


def _general_draft(prompt: str, meta: dict[str, Any], round_no: int) -> dict[str, Any]:
    title = derive_title(prompt, "general")
    sections = [
        {
            "heading": "结论先行",
            "paragraphs": [
                f"关于“{title}”，建议先明确目标、约束和验收标准，再决定采用哪种方案。"
                "下面给出一个可快速落地的分析框架，并标出需要进一步验证的假设。",
            ],
            "bullets": ["先定义问题与成功标准", "再比较方案与成本", "最后确定最小验证动作"],
        },
        {
            "heading": "关键分析",
            "paragraphs": [
                "从使用场景、成本结构和可维护性三个维度看，没有绝对最优的方案，只有与当前约束最匹配的方案。"
                "如果目标是快速验证，优先选择依赖少、迁移成本低的路径；如果目标是长期稳定，则需要提前考虑数据隔离、权限和审计。",
            ],
            "bullets": ["场景：高频、低风险任务优先自动化", "成本：关注总拥有成本而非单价", "维护：选择团队能长期维护的技术"],
        },
        {
            "heading": "建议动作",
            "paragraphs": ["建议用两周时间做一次小范围验证，用真实任务检验效果，再决定是否扩大投入。"],
            "bullets": ["列出 3 个典型任务", "记录时间、成本与满意度", "根据数据决定下一步"],
        },
    ]
    sections.extend(_knowledge_section(meta))
    if round_no >= 1:
        sections.append(
            {
                "heading": "补充说明",
                "paragraphs": ["本版补充了可验证的假设与边界条件，避免把推断当成事实。"],
                "bullets": ["明确区分事实、推断与假设", "为每个建议设置验证方式", "保留后续调整空间"],
            }
        )
    return {
        "title": title,
        "summary": "结构化的分析与行动建议。",
        "sections": sections,
        "generated_by": "mock",
    }


def _draft(scene: str, prompt: str, meta: dict[str, Any], round_no: int) -> dict[str, Any]:
    if scene == "office":
        return _office_draft(prompt, meta, round_no)
    if scene == "aigc":
        return _aigc_draft(prompt, meta, round_no)
    if scene == "coding":
        return _coding_draft(prompt, meta, round_no)
    return _general_draft(prompt, meta, round_no)


def _review(meta: dict[str, Any]) -> dict[str, Any]:
    scene = meta.get("contract") or meta.get("scene") or "general"
    role = meta.get("role") or "content"
    round_no = int(meta.get("round") or 1)
    if round_no <= 1:
        scores = {
            "office": {"content": 7.3, "audience": 7.5},
            "aigc": {"story": 7.2, "production": 7.4},
            "coding": {"correctness": 7.1, "maintainability": 7.5},
            "general": {"logic": 7.5, "clarity": 7.7},
        }
        issues = {
            "office": [
                {"severity": "medium", "problem": "部分章节缺少量化目标与验收标准，论据偏概念。", "fix": "为关键目标补充数字、责任人和里程碑。"},
                {"severity": "low", "problem": "表格信息密度偏高，单页阅读压力较大。", "fix": "压缩表格行数，或把细节移到备注。"},
            ],
            "aigc": [
                {"severity": "medium", "problem": "角色一致性锚点不够明确，跨镜头形象容易漂移。", "fix": "为每个主要角色固定服装、道具和光线特征。"},
                {"severity": "low", "problem": "第 3 场结尾缺少明确的下一集钩子。", "fix": "在结尾增加一个视觉或台词钩子。"},
            ],
            "coding": [
                {"severity": "medium", "problem": "异常路径与边界条件覆盖不足，测试只覆盖主流程。", "fix": "补充 404、空输入和重复创建等测试。"},
                {"severity": "low", "problem": "README 缺少依赖版本与运行命令的完整说明。", "fix": "补充安装、运行与测试命令。"},
            ],
            "general": [
                {"severity": "medium", "problem": "部分判断缺少验证方式，事实与推断边界不够清晰。", "fix": "为关键判断补充验证动作和失败条件。"},
                {"severity": "low", "problem": "建议动作偏抽象，缺少时间与负责人。", "fix": "补充时间盒与责任人。"},
            ],
        }
        score = scores.get(scene, scores["general"]).get(role, 7.4)
        issue_list = issues.get(scene, issues["general"])
    else:
        scores = {
            "office": {"content": 8.6, "audience": 8.8},
            "aigc": {"story": 8.5, "production": 8.7},
            "coding": {"correctness": 8.4, "maintainability": 8.7},
            "general": {"logic": 8.6, "clarity": 8.8},
        }
        score = scores.get(scene, scores["general"]).get(role, 8.6)
        issue_list = [
            {"severity": "low", "problem": "仍有少量表述可以更精炼。", "fix": "交付前做一次快速通读，保留结论与行动项即可。"}
        ]
    return {
        "score": score,
        "verdict": "pass" if score >= 8 else "revise",
        "issues": issue_list,
        "suggestions": [
            "优先补充可验证的数据与验收标准。",
            "保持结论先行，每个章节都落到行动。",
        ],
    }


class MockLLM:
    def complete(
        self,
        tier: str,
        messages: list[dict[str, Any]],
        meta: dict[str, Any] | None = None,
        want_json: bool = False,
    ) -> str:
        meta = meta or {}
        stage = meta.get("stage") or "draft"
        prompt = meta.get("prompt")
        if not prompt:
            prompt = "\n".join(str(m.get("content", "")) for m in messages if m.get("role") == "user")

        if stage == "agent":
            return json.dumps(
                _agent_decision(messages, str(prompt), meta),
                ensure_ascii=False,
            )

        if stage == "chat":
            if str(prompt).strip().lower() in {"ping", "test", "连接测试"}:
                return "pong（演示模式）"
            return (
                "（演示模式）我现在没有连接真实模型。"
                f"你刚才说：{str(prompt)[:160]}。"
                "请在「设置」里配置模型 API 后再问我一次；"
                "如果你只是想验证流程，可以继续用演示模式。"
            )

        if stage == "plan":
            return json.dumps(
                {
                    "task": str(prompt)[:200],
                    "audience": "项目相关方",
                    "deliverable": "按场景契约输出的结构化交付物",
                    "constraints": ["中文", "内容自洽", "遵守输出格式"],
                    "assumptions": ["演示模式，不依赖外部事实"],
                    "decomposition": ["理解需求", "组织结构", "生成内容", "自检格式"],
                    "approaches": [
                        {"name": "结论先行", "pros": "读者容易抓住重点", "cons": "需要先确定核心观点"},
                        {"name": "背景铺垫", "pros": "信息完整", "cons": "节奏较慢"},
                    ],
                    "chosen_approach": "结论先行，再补背景与行动项",
                    "risks": ["演示模式的数据为占位内容", "真实事实需要资料库或联网补充"],
                    "verification": ["检查章节完整", "检查格式契约", "检查是否包含用户约束"],
                    "section_plan": [
                        {"heading": "概述", "goal": "给出结论与背景", "evidence": ["用户输入"]},
                        {"heading": "要点", "goal": "展开关键论据与行动", "evidence": ["资料库或联网结果"]},
                    ],
                    "signature": {
                        "big_idea": "先给结论，再用具体证据和行动项支撑",
                        "wow_moment": "一个可复述的核心判断 + 一个具体例子",
                        "visual_metaphor": "从问题到行动的路线图",
                        "specific_details": ["一个核心数字", "一个具体场景", "一个可执行动作"],
                        "anti_patterns": ["空泛开场", "堆砌 bullet", "只有观点没有证据"],
                        "acceptance": ["读者能复述核心观点", "每个章节有具体细节", "下一步可执行"],
                    },
                },
                ensure_ascii=False,
            )

        if stage == "route":
            scene, confidence, reason = heuristic_route(prompt)
            payload: dict[str, Any] = {
                "scene": scene,
                "task": {
                    "office": "生成办公交付物",
                    "aigc": "生成短剧分镜",
                    "coding": "实现代码方案",
                    "general": "通用分析",
                }.get(scene, "通用分析"),
                "confidence": confidence,
                "reason": reason,
            }
        elif stage == "review":
            payload = _review(meta)
        else:
            scene = meta.get("contract") or meta.get("scene") or "general"
            round_no = int(meta.get("round") or 0)
            payload = _draft(scene, prompt, meta, round_no)

        return json.dumps(payload, ensure_ascii=False)
