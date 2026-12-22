"""Knowledge base: ingest, chunk, embed and hybrid retrieval."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.config import Settings
from app.core.gateway import BudgetExceeded, LLMGateway, LLMError
from app.core.security import guess_mime, safe_filename
from app.database import SessionLocal
from app.models import KnowledgeChunk, KnowledgeDoc, new_id
from app.rag.embeddings import cosine, keyword_score, local_embed
from app.rag.ingest import IngestError, chunk_text, parse_file


class KnowledgeBase:
    def __init__(self, settings: Settings, gateway: LLMGateway):
        self.settings = settings
        self.gateway = gateway

    def _embed(self, texts: list[str], task_id: str | None = None) -> list[list[float]]:
        try:
            vectors = self.gateway.embed(
                texts, task_id=task_id, agent="资料库索引"
            )
            if len(vectors) == len(texts) and vectors:
                return vectors
        except BudgetExceeded:
            raise
        except LLMError:
            pass
        return [local_embed(text, self.settings.embedding.dim) for text in texts]

    def ingest(
        self,
        filename: str,
        data: bytes,
        title: str | None = None,
        mime: str | None = None,
        owner_id: str | None = None,
    ) -> KnowledgeDoc:
        max_bytes = self.settings.max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise IngestError(f"文件超过 {self.settings.max_upload_mb} MB 上限")
        if not data:
            raise IngestError("文件为空")
        safe_name = safe_filename(filename)
        doc_id = new_id()
        directory = self.settings.knowledge_dir / doc_id
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / safe_name
        path.write_bytes(data)
        try:
            text = parse_file(path, mime or "", safe_name)
            chunks = chunk_text(text)
            if not chunks:
                raise IngestError("文件没有可索引的文本内容")
            vectors = self._embed(chunks)
        except Exception:
            shutil.rmtree(directory, ignore_errors=True)
            raise

        doc = KnowledgeDoc(
            id=doc_id,
            owner_id=owner_id,
            title=(title or Path(safe_name).stem).strip()[:255] or safe_name,
            filename=safe_name,
            mime=mime or guess_mime(safe_name),
            size=len(data),
            status="ready",
            chunk_count=len(chunks),
        )
        try:
            with SessionLocal() as db:
                db.add(doc)
                db.flush()
                for index, (chunk, vector) in enumerate(zip(chunks, vectors)):
                    db.add(
                        KnowledgeChunk(
                            doc_id=doc_id,
                            idx=index,
                            content=chunk,
                            embedding=vector,
                            meta={"title": doc.title, "filename": safe_name},
                        )
                    )
                db.commit()
                db.refresh(doc)
                return doc
        except Exception:
            shutil.rmtree(directory, ignore_errors=True)
            raise

    def search(
        self,
        query: str,
        top_k: int = 5,
        task_id: str | None = None,
        owner_id: str | None = None,
    ) -> list[dict[str, Any]]:
        query = (query or "").strip()
        if not query:
            return []
        with SessionLocal() as db:
            statement = (
                select(KnowledgeChunk, KnowledgeDoc.title)
                .join(KnowledgeDoc, KnowledgeDoc.id == KnowledgeChunk.doc_id)
                .where(KnowledgeDoc.status == "ready")
            )
            if owner_id is not None:
                statement = statement.where(KnowledgeDoc.owner_id == owner_id)
            rows = db.execute(statement).all()
        if not rows:
            return []
        query_vector = self._embed([query], task_id=task_id)[0]
        hits: list[dict[str, Any]] = []
        for chunk, title in rows:
            vector = cosine(query_vector, chunk.embedding or [])
            keyword = keyword_score(query, chunk.content)
            score = round(0.65 * vector + 0.35 * keyword, 4)
            hits.append(
                {
                    "doc_id": chunk.doc_id,
                    "title": title,
                    "chunk_id": chunk.id,
                    "idx": chunk.idx,
                    "content": chunk.content,
                    "score": score,
                    "vector_score": round(vector, 4),
                    "keyword_score": keyword,
                }
            )
        hits.sort(key=lambda item: item["score"], reverse=True)
        return hits[:top_k]

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        task_id: str | None = None,
        owner_id: str | None = None,
    ) -> list[dict[str, Any]]:
        results = self.search(
            query, top_k=top_k, task_id=task_id, owner_id=owner_id
        )
        for item in results:
            item["content"] = item["content"][:900]
        return results

    def delete(self, doc_id: str) -> bool:
        with SessionLocal() as db:
            doc = db.get(KnowledgeDoc, doc_id)
            if not doc:
                return False
            db.delete(doc)
            db.commit()
        shutil.rmtree(self.settings.knowledge_dir / doc_id, ignore_errors=True)
        return True

    def list_docs(self) -> list[KnowledgeDoc]:
        with SessionLocal() as db:
            return list(
                db.scalars(select(KnowledgeDoc).order_by(KnowledgeDoc.created_at.desc())).all()
            )
