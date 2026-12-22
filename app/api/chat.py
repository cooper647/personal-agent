from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_db, require_auth
from app.config import get_settings
from app.core.security import ensure_within
from app.models import ChatArtifact, ChatMessage, ChatSession, utcnow_iso
from app.schemas import (
    ChatMessageCreate,
    ChatMessageOut,
    ChatReplyOut,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionOut,
)
from app.services.agent import run_agent
from app.services.profile import get_profile
from app.services.runtime import get_knowledge

router = APIRouter(
    prefix="/api/chat",
    tags=["chat"],
    dependencies=[Depends(require_auth)],
)


def _session_or_404(db: Session, session_id: str, current: CurrentUser) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.owner_id != current.owner_id:
        raise HTTPException(status_code=404, detail="对话不存在")
    return session


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSession]:
    return list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.owner_id == current.owner_id)
            .order_by(ChatSession.updated_at.desc())
        ).all()
    )


@router.post("/sessions", response_model=ChatSessionOut, status_code=201)
def create_session(
    payload: ChatSessionCreate,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSession:
    session = ChatSession(
        owner_id=current.owner_id,
        title=(payload.title or "新对话")[:200],
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_session(
    session_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSessionDetail:
    session = _session_or_404(db, session_id, current)
    messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id)
        ).all()
    )
    return ChatSessionDetail(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[ChatMessageOut.model_validate(message) for message in messages],
    )


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(
    session_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    session = _session_or_404(db, session_id, current)
    db.delete(session)
    db.commit()


@router.get("/artifacts/{artifact_id}/download")
def download_artifact(
    artifact_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    record = db.get(ChatArtifact, artifact_id)
    if record is None:
        raise HTTPException(status_code=404, detail="文件不存在")
    session = db.get(ChatSession, record.session_id)
    if session is None or session.owner_id != current.owner_id:
        raise HTTPException(status_code=404, detail="文件不存在")
    settings = get_settings()
    try:
        path = ensure_within(settings.data_dir / record.path, settings.data_dir)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="文件不存在") from exc
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(path, media_type=record.mime, filename=record.name)


@router.post("/sessions/{session_id}/messages", response_model=ChatReplyOut)
def send_message(
    session_id: str,
    payload: ChatMessageCreate,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatReplyOut:
    session = _session_or_404(db, session_id, current)
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="消息不能为空")

    user_message = ChatMessage(
        session_id=session_id,
        role="user",
        content=content,
    )
    db.add(user_message)
    if session.title in {"", "新对话"}:
        session.title = content[:40]
    session.updated_at = utcnow_iso()
    db.commit()
    db.refresh(user_message)
    db.refresh(session)

    history = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id.desc())
            .limit(20)
        ).all()
    )
    history.reverse()
    messages = [{"role": message.role, "content": message.content} for message in history]

    profile = get_profile(current.owner_id, db)
    try:
        knowledge = get_knowledge().retrieve(
            content, top_k=3, owner_id=current.owner_id
        )
    except Exception:
        knowledge = []
    search_words = ("搜索", "搜一下", "查一下", "联网", "最新", "新闻", "天气", "官网")
    web_search = payload.web_search or any(word in content for word in search_words)
    result = run_agent(
        messages,
        profile=profile,
        knowledge=knowledge,
        web_search=web_search,
        workspace=payload.workspace,
        session_id=session_id,
        settings=get_settings(),
        db=db,
    )
    assistant_message = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=result["content"],
        tokens=int(result.get("tokens") or 0),
    )
    db.add(assistant_message)
    session.updated_at = utcnow_iso()
    db.commit()
    db.refresh(assistant_message)
    db.refresh(session)
    return ChatReplyOut(
        session=ChatSessionOut.model_validate(session),
        messages=[
            ChatMessageOut.model_validate(user_message),
            ChatMessageOut.model_validate(assistant_message),
        ],
    )
