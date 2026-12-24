"""Image search, download and normalization helpers for PPT generation."""
from __future__ import annotations

import base64
import hashlib
import io
import logging
import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup
from PIL import Image, ImageOps

from app.core.web import USER_AGENT, is_public_url, normalize_search_query
from app.core.workspace import resolve_path

logger = logging.getLogger(__name__)

IMAGE_SEARCH_ENDPOINT = "https://www.bing.com/images/search"
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PAGE_BYTES = 4 * 1024 * 1024
MAX_PAGE_CANDIDATES = 24
MAX_PAGE_ATTEMPTS = 12
MAX_IMAGE_SIDE = 1600
MIN_IMAGE_WIDTH = 160
MIN_IMAGE_HEIGHT = 120


def _strip_fragment(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse(parsed._replace(fragment=""))


def _headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }


def search_images(query: str, limit: int = 3, timeout: float = 15.0) -> list[dict[str, str]]:
    """Search Bing Images and return image URLs without requiring an API key."""
    query = normalize_search_query(query)
    if not query:
        return []
    try:
        response = httpx.get(
            IMAGE_SEARCH_ENDPOINT,
            params={"q": query, "form": "HDRSC2", "first": 1},
            headers=_headers(),
            timeout=timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
    except Exception as exc:  # noqa: BLE001 - image search is best effort
        logger.warning("image search failed: %s", str(exc)[:200])
        return []
    soup = BeautifulSoup(response.text, "html.parser")
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for anchor in soup.select("a.iusc"):
        raw = anchor.get("m")
        if not raw:
            continue
        try:
            import json

            data = json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
        url = _strip_fragment(str(data.get("murl") or ""))
        thumb = _strip_fragment(str(data.get("turl") or ""))
        if not url and not thumb:
            continue
        candidate = url or thumb
        if candidate in seen or not is_public_url(candidate):
            continue
        seen.add(candidate)
        results.append(
            {
                "url": url,
                "thumbnail": thumb,
                "source": str(data.get("purl") or ""),
                "title": str(data.get("t") or data.get("desc") or query)[:200],
                "query": query,
            }
        )
        if len(results) >= max(1, limit):
            break
    return results


def _open_image(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return ImageOps.exif_transpose(image)


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or "transparency" in image.info:
        background = Image.new("RGB", image.size, (255, 255, 255))
        alpha = image.convert("RGBA").split()[-1]
        background.paste(image.convert("RGBA"), mask=alpha)
        return background
    return image.convert("RGB")


def normalize_image(source: Path, dest_dir: Path, stem: str = "image") -> Path:
    """Convert any image to a reasonably sized JPEG that PPT/HTML can embed."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as opened:
        image = _to_rgb(ImageOps.exif_transpose(opened))
        image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)
        target = dest_dir / f"{stem}.jpg"
        image.save(target, "JPEG", quality=88, optimize=True)
    return target


def download_image(url: str, dest_dir: Path, timeout: float = 20.0) -> Path | None:
    url = _strip_fragment(url)
    if not is_public_url(url):
        return None
    try:
        response = httpx.get(
            url,
            headers={**_headers(), "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"},
            timeout=timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
        if not is_public_url(str(response.url)):
            return None
        if len(response.content) > MAX_IMAGE_BYTES:
            return None
        content_type = str(response.headers.get("content-type") or "").lower()
        if content_type and not content_type.startswith("image/"):
            return None
        with Image.open(io.BytesIO(response.content)) as opened:
            _to_rgb(ImageOps.exif_transpose(opened))
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
        return normalize_image_from_bytes(response.content, dest_dir, f"web-{digest}")
    except Exception as exc:  # noqa: BLE001 - skip bad image candidates
        logger.warning("image download failed for %s: %s", url[:160], str(exc)[:200])
        return None


def normalize_image_from_bytes(data: bytes, dest_dir: Path, stem: str) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    image = _to_rgb(_open_image(data))
    image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)
    target = dest_dir / f"{stem}.jpg"
    image.save(target, "JPEG", quality=88, optimize=True)
    return target


def _srcset_urls(value: str) -> list[str]:
    urls: list[str] = []
    for part in str(value or "").split(","):
        bits = part.strip().split()
        if bits:
            urls.append(bits[0])
    return urls


def _is_candidate_image(url: str) -> bool:
    lower = url.lower()
    if not url or lower.startswith(("data:", "blob:", "javascript:")):
        return False
    if not is_public_url(url):
        return False
    path = urlparse(url).path.lower()
    if path.endswith((".svg", ".ico", ".gif")):
        return False
    if any(
        token in lower
        for token in (
            "logo",
            "icon",
            "favicon",
            "avatar",
            "sprite",
            "pixel",
            "tracking",
            "advert",
            "doubleclick",
            "analytics",
            "spacer",
            "1x1",
        )
    ):
        return False
    return True


def image_candidates(html_text: str, base_url: str) -> list[dict[str, str]]:
    """Extract public image candidates from an HTML page in document order."""
    soup = BeautifulSoup(html_text, "html.parser")
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    seen_paths: set[str] = set()

    def add(raw_url: str, alt: str = "") -> None:
        if len(results) >= MAX_PAGE_CANDIDATES:
            return
        raw_url = str(raw_url or "").strip()
        if not raw_url:
            return
        url = _strip_fragment(urljoin(base_url, raw_url))
        if url in seen or not _is_candidate_image(url):
            return
        path = urlparse(url).path.lower()
        if path in seen_paths:
            return
        seen.add(url)
        seen_paths.add(path)
        results.append({"url": url, "alt": str(alt or "").strip()[:200]})

    for meta in soup.select(
        'meta[property="og:image"], meta[property="og:image:secure_url"], '
        'meta[name="twitter:image"], meta[name="twitter:image:src"]'
    ):
        add(str(meta.get("content") or ""), "网页主图")

    for image in soup.select("img"):
        alt = str(image.get("alt") or image.get("title") or "")
        for attribute in (
            "src",
            "data-src",
            "data-original",
            "data-lazy-src",
            "data-url",
            "data-image",
        ):
            if image.get(attribute):
                add(str(image.get(attribute)), alt)
        for attribute in ("srcset", "data-srcset"):
            for raw in _srcset_urls(str(image.get(attribute) or "")):
                add(raw, alt)

    for source in soup.select("source[srcset]"):
        for raw in _srcset_urls(str(source.get("srcset") or "")):
            add(raw, "")
    return results


def extract_images_from_page(
    page_url: str,
    dest_dir: Path,
    limit: int = 3,
    timeout: float = 20.0,
) -> list[dict[str, Any]]:
    """Fetch a public webpage and return downloaded images from its <img>/og:image tags."""
    page_url = _strip_fragment(page_url)
    if not is_public_url(page_url):
        return []
    try:
        response = httpx.get(
            page_url,
            headers={**_headers(), "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
            timeout=timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
        if not is_public_url(str(response.url)):
            return []
        content_type = str(response.headers.get("content-type") or "").lower()
        if content_type and "html" not in content_type:
            return []
        if len(response.content) > MAX_PAGE_BYTES:
            return []
    except Exception as exc:  # noqa: BLE001 - page extraction is best effort
        logger.warning("page image extraction failed for %s: %s", page_url[:160], str(exc)[:200])
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    page_title = soup.title.get_text(" ", strip=True)[:120] if soup.title else ""
    extracted: list[dict[str, Any]] = []
    for candidate in image_candidates(response.text, str(response.url))[:MAX_PAGE_ATTEMPTS]:
        target = download_image(candidate["url"], dest_dir, timeout=10.0)
        if target is None:
            continue
        try:
            with Image.open(target) as image:
                if image.width < MIN_IMAGE_WIDTH or image.height < MIN_IMAGE_HEIGHT:
                    continue
        except Exception:  # noqa: BLE001
            continue
        extracted.append(
            {
                "path": str(target),
                "caption": candidate.get("alt") or page_title or "网页图片",
                "source": candidate["url"],
                "page": str(response.url),
                "query": "",
            }
        )
        if len(extracted) >= max(1, limit):
            break
    return extracted


def resolve_image(image: Any, ctx: Any, stem: str = "image") -> dict[str, Any] | None:
    """Resolve a draft image spec (local path, URL or search query) to a local file."""
    if image is None:
        return None
    if isinstance(image, str):
        image = {"query": image}
    if not isinstance(image, dict):
        return None
    caption = str(image.get("caption") or "").strip()
    dest_dir = Path(ctx.outputs) / "images"
    dest_dir.mkdir(parents=True, exist_ok=True)
    source = str(image.get("source") or "").strip()
    if image.get("path"):
        local = None
        roots = [getattr(ctx, "workspace", None)]
        preference_root = (getattr(ctx, "preferences", {}) or {}).get("workspace_root")
        if preference_root:
            roots.append(preference_root)
        for root in roots:
            if not root:
                continue
            try:
                candidate = resolve_path(root, str(image["path"]))
            except Exception:  # noqa: BLE001
                continue
            if candidate.exists() and candidate.is_file():
                local = candidate
                break
        if local is not None:
            target = normalize_image(local, dest_dir, f"local-{stem}")
            return {
                "path": str(target),
                "caption": caption or local.name,
                "source": "workspace",
                "query": "",
            }
    page = str(image.get("page") or "").strip()
    if page and getattr(ctx.settings, "web_search_enabled", True):
        for candidate in extract_images_from_page(page, dest_dir, limit=3):
            if caption:
                candidate["caption"] = caption
            return candidate
    url = str(image.get("url") or "").strip()
    if url:
        target = download_image(url, dest_dir)
        if target is not None:
            return {
                "path": str(target),
                "caption": caption or "图片",
                "source": url,
                "page": "",
                "query": "",
            }
        if getattr(ctx.settings, "web_search_enabled", True):
            for candidate in extract_images_from_page(url, dest_dir, limit=3):
                if caption:
                    candidate["caption"] = caption
                return candidate
    query = str(image.get("query") or "").strip()
    if query and getattr(ctx.settings, "web_search_enabled", True):
        for result in search_images(query, limit=3):
            for candidate in (result.get("url"), result.get("thumbnail")):
                if not candidate:
                    continue
                target = download_image(candidate, dest_dir)
                if target is not None:
                    return {
                        "path": str(target),
                        "caption": caption or result.get("title") or query,
                        "source": result.get("source") or candidate,
                        "query": query,
                    }
    return None


def image_data_uri(path: str | Path) -> str:
    file_path = Path(path)
    mime = mimetypes.guess_type(file_path.name)[0] or "image/jpeg"
    encoded = base64.b64encode(file_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"
