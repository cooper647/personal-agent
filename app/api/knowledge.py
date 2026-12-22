from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentUser, get_current_user, get_db, require_auth
from app.api.uploads import read_upload_limited
from app.config import get_settings
from app.models import KnowledgeDoc
from app.rag.ingest import IngestError
from app.schemas import (
    KnowledgeDocOut,
    SearchHit,
    SearchRequest,
    SearchResponse,
)
from app.services.runtime import get_knowledge

router = APIRouter(
    prefix="/api/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(require_auth)],
)


@router.get("", response_model=list[KnowledgeDocOut])
def list_documents(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[KnowledgeDoc]:
    query = select(KnowledgeDoc).order_by(KnowledgeDoc.created_at.desc())
    if not current.is_admin:
        query = query.where(KnowledgeDoc.owner_id == current.owner_id)
    return list(db.scalars(query).all())


@router.post("/upload", response_model=KnowledgeDocOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    current: CurrentUser = Depends(get_current_user),
) -> KnowledgeDoc:
    settings = get_settings()
    data = await read_upload_limited(
        file, settings.max_upload_mb * 1024 * 1024
    )
    try:
        return await run_in_threadpool(
            get_knowledge().ingest,
            file.filename or "upload.txt",
            data,
            title,
            file.content_type,
            current.owner_id,
        )
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    doc = db.get(KnowledgeDoc, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="资料不存在")
    if not current.is_admin and doc.owner_id != current.owner_id:
        raise HTTPException(status_code=404, detail="资料不存在")
    if not get_knowledge().delete(doc_id):
        raise HTTPException(status_code=404, detail="资料不存在")


@router.post("/search", response_model=SearchResponse)
def search_knowledge(
    payload: SearchRequest,
    current: CurrentUser = Depends(get_current_user),
) -> SearchResponse:
    results = get_knowledge().search(
        payload.query, top_k=payload.top_k, owner_id=current.owner_id
    )
    hits = [
        SearchHit(
            doc_id=item["doc_id"],
            title=item["title"],
            chunk_id=item["chunk_id"],
            idx=item["idx"],
            content=item["content"],
            score=item["score"],
            vector_score=item["vector_score"],
            keyword_score=item["keyword_score"],
        )
        for item in results
    ]
    return SearchResponse(query=payload.query, hits=hits)
