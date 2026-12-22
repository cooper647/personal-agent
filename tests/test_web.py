from __future__ import annotations

from app.core.web import fetch_url, format_results, normalize_search_query, search_web


class FakeResponse:
    text = """
    <html><body>
      <li class="b_algo">
        <h2><a href="https://example.com/a">Example A</a></h2>
        <div class="b_caption"><p>First snippet.</p></div>
      </li>
      <li class="b_algo">
        <h2><a href="https://example.com/b">Example B</a></h2>
        <div class="b_caption"><p>Second snippet.</p></div>
      </li>
    </body></html>
    """

    def raise_for_status(self) -> None:
        return None


def test_normalize_search_query_for_weather():
    assert normalize_search_query("帮我整理一份上海最近7天的天气情况") == "上海 天气预报 7天"
    assert normalize_search_query("上海 7天天气预报") == "上海 天气预报 7天"
    assert normalize_search_query("帮我查一下 Python 3.13 发布日期") == "Python 3.13 发布日期"


def test_fetch_url_extracts_readable_text(monkeypatch):
    class PageResponse:
        text = (
            "<html><head><title>Example Page</title></head><body>"
            "<header>Navigation</header><main><h1>Hello</h1><p>World</p></main>"
            "<script>alert(1)</script></body></html>"
        )
        status_code = 200
        headers: dict[str, str] = {}
        is_redirect = False
        url = "https://example.com/page"

        def raise_for_status(self) -> None:
            return None

    monkeypatch.setattr("app.core.web.is_public_url", lambda url: True)
    monkeypatch.setattr("app.core.web.httpx.get", lambda *args, **kwargs: PageResponse())
    page = fetch_url("https://example.com/page", max_chars=1000)
    assert page["title"] == "Example Page"
    assert "Hello" in page["text"]
    assert "World" in page["text"]
    assert "alert(1)" not in page["text"]
    assert "Navigation" not in page["text"]


def test_search_web_parses_bing_results(monkeypatch):
    calls = {}

    def fake_get(url, params=None, headers=None, timeout=None, follow_redirects=None):
        calls["url"] = url
        calls["params"] = params
        return FakeResponse()

    monkeypatch.setattr("app.core.web.httpx.get", fake_get)
    results = search_web("python release", max_results=2, endpoint="https://search.test/")
    assert calls["url"] == "https://search.test/"
    assert calls["params"] == {"q": "python release"}
    assert results == [
        {"title": "Example A", "url": "https://example.com/a", "snippet": "First snippet."},
        {"title": "Example B", "url": "https://example.com/b", "snippet": "Second snippet."},
    ]
    formatted = format_results(results)
    assert "https://example.com/a" in formatted
    assert "[2]" in formatted
