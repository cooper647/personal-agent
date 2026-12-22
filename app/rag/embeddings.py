"""Local fallback embeddings and hybrid similarity helpers.

The platform prefers an API embedding model when configured.  When none is
available (demo mode / air-gapped test), deterministic character n-gram
hashing gives a usable lexical vector so the RAG flow still works.
"""
from __future__ import annotations

import hashlib
import re
from typing import Iterable

import numpy as np

_WORD_RE = re.compile(r"[a-z0-9_]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    text = (text or "").lower()
    words = _WORD_RE.findall(text)
    chars = _CJK_RE.findall(text)
    bigrams = [a + b for a, b in zip(chars, chars[1:])]
    trigrams = [a + b + c for a, b, c in zip(chars, chars[1:], chars[2:])]
    return words + chars + bigrams + trigrams


def local_embed(text: str, dim: int = 512) -> list[float]:
    vec = np.zeros(dim, dtype=np.float32)
    for token in tokenize(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] & 1 else -1.0
        vec[index] += sign * (1.0 + 0.15 * min(len(token), 8))
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


def cosine(a: Iterable[float], b: Iterable[float]) -> float:
    left = np.asarray(list(a), dtype=np.float32)
    right = np.asarray(list(b), dtype=np.float32)
    if left.size == 0 or right.size == 0 or left.size != right.size:
        return 0.0
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator == 0:
        return 0.0
    return float(np.dot(left, right) / denominator)


def keyword_score(query: str, content: str) -> float:
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return 0.0
    content_tokens = set(tokenize(content))
    matched = query_tokens & content_tokens
    return round(len(matched) / len(query_tokens), 4)
