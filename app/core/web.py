"""Web search tool backed by Bing's HTML results (no API key required)."""
from __future__ import annotations

import ipaddress
import re
import socket
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

DEFAULT_ENDPOINT = "https://www.bing.com/search"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


class WebSearchError(RuntimeError):
    pass


class WebFetchError(RuntimeError):
    pass


def _clean(text: str | None) -> str:
    return " ".join((text or "").split())[:800]


def normalize_search_query(query: str) -> str:
    """Turn a conversational request into a compact search query.

    Bing is sensitive to query shape: "帮我整理一份上海最近7天的天气情况"
    returns dictionary pages for "帮", while "上海 天气预报 7天" returns
    weather sites.  This is intentionally small and deterministic.
    """
    text = " ".join((query or "").split())
    if not text:
        return ""
    text = re.sub(
        r"^(请|麻烦|帮我|帮忙|给我|我想|我要|想请你|请你)+",
        "",
        text,
    ).strip()
    text = re.sub(
        r"^(整理一份|写一份|做一份|生成一份|查一下|搜索一下|查一查|搜一下|查|搜|看看|了解一下)",
        "",
        text,
    ).strip()
    text = re.sub(
        r"(的情况|情况|的信息|信息|的内容|内容|怎么样|如何|是什么|吗|呢|吧)$",
        "",
        text,
    ).strip()
    text = text.strip("，。,.!? ")
    if "天气" in text:
        cleaned = re.sub(
            r"(今天|明天|昨天|现在|当前|最近|未来|本周|这周|7天|七天|一周|的|\s+)",
            "",
            text,
        )
        match = re.search(r"([\u4e00-\u9fa5]{2,8}?)天气", cleaned)
        city = match.group(1) if match else ""
        if any(word in text for word in ("7天", "七天", "一周", "最近")):
            return f"{city} 天气预报 7天".strip()
        return f"{city} 天气预报".strip()
    return text


def search_web(
    query: str,
    max_results: int = 5,
    endpoint: str = DEFAULT_ENDPOINT,
    timeout: float = 15.0,
) -> list[dict[str, str]]:
    query = normalize_search_query(query)
    if not query:
        return []
    try:
        response = httpx.get(
            endpoint,
            params={"q": query},
            headers={
                "User-Agent": USER_AGENT,
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            },
            timeout=timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
    except Exception as exc:  # noqa: BLE001 - surface a useful tool error
        raise WebSearchError(f"搜索请求失败：{str(exc)[:200]}") from exc

    soup = BeautifulSoup(response.text, "html.parser")
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in soup.select("li.b_algo"):
        link = item.select_one("h2 a")
        if link is None:
            continue
        url = str(link.get("href") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        snippet = item.select_one(".b_caption p") or item.select_one("p")
        results.append(
            {
                "title": _clean(link.get_text(" ", strip=True)) or url,
                "url": url,
                "snippet": _clean(snippet.get_text(" ", strip=True) if snippet else ""),
            }
        )
        if len(results) >= max(1, max_results):
            break
    return results


def is_public_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    if parsed.hostname.lower() in {"localhost"}:
        return False
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        infos = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    except (OSError, ValueError):
        return False
    for info in infos:
        try:
            address = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        ):
            return False
    return True


def _fetch_response(url: str, timeout: float, max_redirects: int = 3) -> httpx.Response:
    current = url
    for _ in range(max_redirects + 1):
        if not is_public_url(current):
            raise WebFetchError("只允许抓取公网 HTTP/HTTPS 页面")
        try:
            response = httpx.get(
                current,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                },
                timeout=timeout,
                follow_redirects=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise WebFetchError(f"网页抓取失败：{str(exc)[:200]}") from exc
        if response.is_redirect:
            location = response.headers.get("location")
            if not location:
                raise WebFetchError("网页重定向缺少目标")
            current = urljoin(current, location)
            continue
        try:
            response.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            raise WebFetchError(f"网页返回错误：{response.status_code}") from exc
        return response
    raise WebFetchError("网页重定向次数过多")


def fetch_url(url: str, max_chars: int = 6000, timeout: float = 15.0) -> dict[str, Any]:
    max_chars = max(500, min(int(max_chars or 6000), 12000))
    response = _fetch_response(url, timeout=timeout)
    soup = BeautifulSoup(response.text, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript", "svg", "form", "nav", "footer", "header"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())
    return {
        "title": title,
        "url": str(response.url),
        "text": text[:max_chars],
        "truncated": len(text) > max_chars,
    }


def format_results(results: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for index, result in enumerate(results, start=1):
        lines.append(
            f"[{index}] {result.get('title', '')}\n"
            f"URL: {result.get('url', '')}\n"
            f"摘要: {result.get('snippet', '')}"
        )
    return "\n\n".join(lines)
