"""Personal chat agent loop with a small, explicit JSON tool protocol."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.gateway import LLMFormatError
from app.core.web import fetch_url, format_results, normalize_search_query, search_web
from app.services.chat import build_chat_system_prompt
from app.services.chat_tools import execute_tool
from app.services.runtime import get_gateway

MAX_STEPS = 4


def _parse_json(content: str) -> dict[str, Any] | None:
    text = (content or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    if not text:
        return None
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            value = json.loads(text[start : end + 1])
            return value if isinstance(value, dict) else None
        except json.JSONDecodeError:
            return None


def _tool_protocol(web_search: bool, workspace: bool) -> str:
    tools: list[str] = [
        'office_generate: {"kind":"docx|pptx|xlsx|html","title":"...","subtitle":"...","summary":"...","sections":[{"heading":"...","paragraphs":["..."],"bullets":["..."],"table":{"headers":["..."],"rows":[["..."]]},"image":{"query":"图片搜索词","page":"网页地址","caption":"图片说明"}}],"images":[{"query":"..."}],"style":"magazine|swiss"}',
    ]
    if web_search:
        tools.append('web_search: {"query":"...","max_results":5}')
        tools.append('web_fetch: {"url":"https://...","max_chars":6000}')
    if workspace:
        tools.extend(
            [
                'workspace_list: {"path":"."}',
                'workspace_read: {"path":"相对路径"}',
                'workspace_write: {"path":"相对路径","content":"完整文件内容"}',
            ]
        )
    return f"""【工具】
你可以使用以下工具（不是每个都必须用）：
{chr(10).join("- " + item for item in tools)}

【工具调用协议】
每一轮只输出一个 JSON 对象，不要用 Markdown 代码块包裹，不要输出额外解释：
- 调用工具：{{"tool":"工具名","arguments":{{...}}}}
- 最终回答：{{"final":"给用户的最终回答"}}
工具结果会以 user 消息返回，格式是「工具返回：...」。拿到足够信息后必须输出 final。
最多调用 {MAX_STEPS} 次工具；不要重复同一个调用。

【使用规则】
1. 用户要 Word / PPT / Excel 时，直接调用 office_generate，不要只回复「请交给团队」。sections 至少有一个 heading，并带 paragraphs、bullets、table 或 image 之一。Excel 请把数据放在 table 里。用户要 Guizang / 归藏风格 / 网页 PPT 时用 kind=html，并可用 style=magazine 或 swiss。用户要配图/图片/插图时，在相关 section 的 image 中给出 query 和 caption；如果用户给了网页链接并要“从网页抓图”，用 image.page 填入该链接；不要编造图片 URL；PPT 建议 2-4 张，没有合适图片时宁可不放。
2. 你确实拥有 web_search / web_fetch 工具，不要说自己没有联网能力。用户要求联网、搜索、天气、新闻、最新/最近/今天/当前、价格、汇率、赛事、政策、官网/链接时，必须调用 web_search；如果系统已经给出预取结果，直接使用。query 用简洁关键词，例如用户说“帮我整理上海最近7天天气”时用“上海 天气预报 7天”，不要复制整句口语。搜索结果只有标题和摘要；需要具体数据（例如天气表、新闻正文、价格）时，用 web_fetch 打开最相关的 1-2 个链接。预取结果中如果已经包含网页正文，直接使用，不要再重复抓取。引用来源用 [1]、[2]，并在最终回答末尾列出对应 URL。
3. 用户明确要求读取或修改工作区文件时才调用 workspace_*；写文件前先 workspace_read 看原内容，不要覆盖未确认的重要文件；不要修改 .env、.git、.ssh；不要执行 shell。
4. 工具失败时，把失败原因告诉用户，并给出下一步建议；不要编造工具结果。
5. 最终回答用中文，先给结论；不要用 ** 或 - 作为列表符号，列点用 1. 2. 3.；文件下载链接用 [文件名](URL) 的形式。
6. 如果用户只是闲聊或问知识，直接 final，不要为了用工具而用工具。"""


def _is_time_sensitive(prompt: str) -> bool:
    words = (
        "天气",
        "新闻",
        "最新",
        "最近",
        "今天",
        "明天",
        "现在",
        "当前",
        "实时",
        "价格",
        "汇率",
        "股价",
        "比赛",
        "赛程",
        "政策",
        "官网",
        "搜索",
        "搜一下",
        "查一下",
        "联网",
    )
    return any(word in prompt for word in words)


def run_agent(
    history: list[dict[str, str]],
    *,
    profile: dict[str, str],
    knowledge: list[dict[str, Any]],
    web_search: bool,
    workspace: bool,
    session_id: str,
    settings: Settings,
    db: Session,
) -> dict[str, Any]:
    system = build_chat_system_prompt(profile, knowledge) + "\n\n" + _tool_protocol(
        web_search, workspace
    )
    user_prompt = next(
        (message["content"] for message in reversed(history) if message.get("role") == "user"),
        "",
    )
    total_tokens = 0
    sources: list[dict[str, Any]] = []
    artifacts: list[dict[str, Any]] = []
    final: str | None = None

    conversation: list[dict[str, Any]] = [{"role": "system", "content": system}]
    if web_search and _is_time_sensitive(user_prompt):
        try:
            prefetched = search_web(
                normalize_search_query(user_prompt),
                max_results=settings.web_search_max_results,
                endpoint=settings.web_search_endpoint,
                timeout=settings.web_search_timeout,
            )
        except Exception as exc:  # noqa: BLE001 - let the model retry via the tool
            prefetched = []
            prefetch_error = str(exc)[:200]
        else:
            prefetch_error = ""
        if prefetched:
            sources.extend(prefetched)
            conversation.append(
                {
                    "role": "system",
                    "content": (
                        "【本轮预取的联网搜索结果】\n"
                        + format_results(prefetched)
                        + "\n以上结果已经通过 web_search 获取。请基于这些结果回答；"
                        "如果还不够，可以再调用 web_search 补充。不要声称自己没有联网能力。"
                    ),
                }
            )
            pages: list[dict[str, Any]] = []
            for item in prefetched[:2]:
                try:
                    pages.append(
                        fetch_url(
                            str(item.get("url") or ""),
                            max_chars=2500,
                            timeout=settings.web_search_timeout,
                        )
                    )
                except Exception:  # noqa: BLE001 - snippets are still useful
                    continue
            if pages:
                conversation.append(
                    {
                        "role": "system",
                        "content": "【预取网页正文】\n" + "\n\n".join(
                            f"[{index}] {page.get('title', '')} - {page.get('url', '')}\n"
                            f"{page.get('text', '')}"
                            for index, page in enumerate(pages, start=1)
                        ),
                    }
                )
        else:
            detail = f"（{prefetch_error}）" if prefetch_error else ""
            conversation.append(
                {
                    "role": "system",
                    "content": (
                        "本轮预取的联网搜索没有返回结果"
                        + detail
                        + "。你仍然拥有 web_search 工具，可以换一个更简洁的关键词再试；"
                        "不要声称自己没有联网能力。"
                    ),
                }
            )
    conversation.extend(history)

    for _step in range(MAX_STEPS + 1):
        try:
            response = get_gateway().chat(
                conversation,
                tier="main",
                agent="对话",
                task_id=None,
                want_json=True,
                meta={
                    "stage": "agent",
                    "prompt": user_prompt,
                    "web_search": web_search,
                    "workspace": workspace,
                },
            )
        except LLMFormatError as exc:
            # A provider may ignore JSON mode; use the raw answer rather than
            # failing the whole chat turn.
            final = exc.content or "模型返回了无法解析的内容，请再试一次。"
            break
        total_tokens += response.total_tokens
        parsed = _parse_json(response.content)

        if parsed and parsed.get("tool"):
            name = str(parsed.get("tool"))
            arguments = parsed.get("arguments") or {}
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    arguments = {}
            if not isinstance(arguments, dict):
                arguments = {}
            if name == "web_search" and not web_search:
                result: dict[str, Any] = {"error": "联网搜索未开启"}
            elif name.startswith("workspace_") and not workspace:
                result = {"error": "工作区访问未开启"}
            else:
                try:
                    result = execute_tool(
                        name,
                        arguments,
                        session_id=session_id,
                        profile=profile,
                        settings=settings,
                        db=db,
                    )
                except Exception as exc:  # noqa: BLE001 - tool errors go back to the model
                    result = {"error": str(exc)[:800]}
                else:
                    if name == "web_search":
                        sources.extend(result.get("results") or [])
                    elif name == "office_generate":
                        artifacts.extend(result.get("artifacts") or [])
            conversation.append({"role": "assistant", "content": response.content})
            conversation.append(
                {
                    "role": "user",
                    "content": "工具返回：" + json.dumps(result, ensure_ascii=False)[:12000],
                }
            )
            continue

        if parsed and "final" in parsed:
            final = str(parsed["final"])
        else:
            final = response.content
        break

    if final is None:
        final = "工具调用次数已达上限。请把任务拆小一点，或告诉我你希望我优先查/改哪一部分。"

    # Make citations and generated files visible even if the model omitted them.
    seen_urls: set[str] = set()
    source_lines: list[str] = []
    for source in sources:
        url = str(source.get("url") or "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        source_lines.append(
            f"[{len(source_lines) + 1}] {source.get('title', '')} - {url}"
        )
        if len(source_lines) >= 8:
            break
    if source_lines and not all(url in final for url in seen_urls):
        final += "\n\n参考来源：\n" + "\n".join(source_lines)

    missing_artifacts = [
        item for item in artifacts if str(item.get("download_url") or "") not in final
    ]
    if missing_artifacts:
        final += "\n\n文件：\n" + "\n".join(
            f"[{item.get('name', '文件')}]({item.get('download_url', '')})"
            for item in missing_artifacts
        )

    return {
        "content": final,
        "tokens": total_tokens,
        "sources": sources,
        "artifacts": artifacts,
    }
