"""Streaming upload helpers with a hard byte limit."""
from __future__ import annotations

from fastapi import HTTPException, UploadFile

CHUNK_SIZE = 1024 * 1024


async def read_upload_limited(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks and reject as soon as the limit is exceeded.

    The whole request body is never materialised before the size check.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"文件超过 {max_bytes // (1024 * 1024)} MB 上限",
            )
        chunks.append(chunk)
    return b"".join(chunks)
