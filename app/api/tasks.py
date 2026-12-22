from __future__ import annotations

import asyncio
import json
import shutil
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentUser, get_current_user, get_db, require_auth
from app.api.serializers import task_detail
from app.config import get_settings
from app.core.events import emit_event
from app.core.quota import daily_usage_for_owner
from app.core.security import is_within
from app.database import SessionLocal
from app.models import Artifact, Task, TaskEvent, TaskFeedback, utcnow_iso
from app.schemas import (
    EventOut,
    FeedbackCreate,
    FeedbackOut,
    TaskCreate,
    TaskDetail,
    TaskOut,
)
from app.services.task_service import create_task

router = APIRouter(
    prefix="/api/tasks",
    tags=["tasks"],
    dependencies=[Depends(require_auth)],
)

TERMINAL = {"succeeded", "failed", "canceled"}


def _can_access(task: Task, current: CurrentUser) -> bool:
    if current.is_admin:
        return True
    return task.owner_id is not None and task.owner_id == current.owner_id


def _require_access(task: Task, current: CurrentUser) -> None:
    if not _can_access(task, current):
        # Do not reveal whether the task exists.
        raise HTTPException(status_code=404, detail="任务不存在")


def _fetch_event_batch(task_id: str, last: int) -> tuple[list[dict], str | None]:
    with SessionLocal() as db:
        rows = list(
            db.scalars(
                select(TaskEvent)
                .where(TaskEvent.task_id == task_id, TaskEvent.id > last)
                .order_by(TaskEvent.id)
                .limit(200)
            ).all()
        )
        current = db.get(Task, task_id)
        payloads = [
            {
                "id": row.id,
                "type": row.type,
                "message": row.message,
                "payload": row.payload,
                "created_at": row.created_at,
            }
            for row in rows
        ]
        return payloads, current.status if current else None


@router.post("", response_model=TaskOut, status_code=201)
def create_task_endpoint(
    payload: TaskCreate,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    if payload.scene != "auto":
        from app.core.agents import get_agent_config

        if payload.scene not in get_agent_config().scenes:
            raise HTTPException(status_code=400, detail="未知场景")
    if current.owner_id and current.daily_token_quota > 0:
        used = daily_usage_for_owner(current.owner_id, db)
        if used >= current.daily_token_quota:
            raise HTTPException(
                status_code=429,
                detail=(
                    f"今日 token 配额已用尽（{used}/{current.daily_token_quota}），"
                    "请明天再试或联系管理员调整配额。"
                ),
            )
    params = payload.params.model_dump(exclude_none=True)
    return create_task(
        db,
        payload.prompt,
        scene=payload.scene,
        params=params,
        owner_id=current.owner_id,
    )


@router.get("", response_model=list[TaskOut])
def list_tasks(
    status: str | None = Query(default=None),
    scene: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Task]:
    query = select(Task).order_by(Task.created_at.desc(), Task.id.desc())
    if not current.is_admin:
        query = query.where(Task.owner_id == current.owner_id)
    if status:
        query = query.where(Task.status == status)
    if scene:
        query = query.where(
            or_(Task.scene == scene, Task.resolved_scene == scene)
        )
    if q:
        pattern = f"%{q}%"
        query = query.where(or_(Task.title.ilike(pattern), Task.prompt.ilike(pattern)))
    query = query.offset(offset).limit(limit)
    return list(db.scalars(query).all())


@router.get("/{task_id}", response_model=TaskDetail)
def get_task(
    task_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskDetail:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    return task_detail(db, task)


@router.get("/{task_id}/events/list", response_model=list[EventOut])
def list_events(
    task_id: str,
    after: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=1000),
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskEvent]:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    query = (
        select(TaskEvent)
        .where(TaskEvent.task_id == task_id, TaskEvent.id > after)
        .order_by(TaskEvent.id)
        .limit(limit)
    )
    return list(db.scalars(query).all())


@router.get("/{task_id}/events")
async def stream_events(
    task_id: str,
    request: Request,
    after: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    current: CurrentUser = Depends(get_current_user),
) -> StreamingResponse:
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None or not _can_access(task, current):
            raise HTTPException(status_code=404, detail="任务不存在")
    try:
        start = max(after, int(last_event_id or 0))
    except ValueError:
        start = after

    async def event_stream():
        last = start
        last_heartbeat = time.monotonic()
        while True:
            payloads, current_status = await run_in_threadpool(
                _fetch_event_batch, task_id, last
            )
            for payload in payloads:
                last = int(payload["id"])
                yield (
                    f"id: {last}\n"
                    "event: task\n"
                    f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                )
            if payloads:
                last_heartbeat = time.monotonic()
            if current_status is None:
                break
            if current_status in TERMINAL and len(payloads) < 200:
                yield "event: end\ndata: {}\n\n"
                break
            if await request.is_disconnected():
                break
            if time.monotonic() - last_heartbeat > 10:
                yield ": ping\n\n"
                last_heartbeat = time.monotonic()
            await asyncio.sleep(0.3)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{task_id}/cancel", response_model=TaskOut)
def cancel_task(
    task_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    if task.status in TERMINAL:
        return task
    if task.status == "queued":
        # Atomic: either this request cancels the queued task, or a worker
        # already claimed it and we fall through to the running path.
        result = db.execute(
            update(Task)
            .where(Task.id == task_id, Task.status == "queued")
            .values(
                status="canceled",
                cancel_requested=True,
                error="任务在开始前被取消",
                finished_at=utcnow_iso(),
            )
        )
        db.commit()
        if result.rowcount:
            db.expire_all()
            task = db.get(Task, task_id)
            emit_event(task_id, "task.canceled", "任务在开始前被取消")
            return task
        db.expire_all()
        task = db.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        if task.status in TERMINAL:
            return task
    task.cancel_requested = True
    db.commit()
    db.refresh(task)
    emit_event(task_id, "cancel.requested", "已请求取消，当前步骤结束后停止")
    return task


@router.post("/{task_id}/retry", response_model=TaskOut, status_code=201)
def retry_task(
    task_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    if task.status in {"queued", "running"}:
        raise HTTPException(status_code=409, detail="任务仍在执行，不能重试")
    if current.owner_id and current.daily_token_quota > 0:
        used = daily_usage_for_owner(current.owner_id, db)
        if used >= current.daily_token_quota:
            raise HTTPException(status_code=429, detail="今日 token 配额已用尽")
    return create_task(
        db,
        task.prompt,
        scene=task.scene,
        params=dict(task.params or {}),
        owner_id=task.owner_id,
    )


@router.delete("/{task_id}", status_code=204)
def delete_task(
    task_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    if task.status in {"queued", "running"}:
        raise HTTPException(status_code=409, detail="任务仍在执行，请先取消")
    db.delete(task)
    db.commit()
    settings = get_settings()
    shutil.rmtree(settings.artifacts_dir / task_id, ignore_errors=True)


@router.post("/{task_id}/feedback", response_model=FeedbackOut, status_code=201)
def submit_feedback(
    task_id: str,
    payload: FeedbackCreate,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskFeedback:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    feedback = TaskFeedback(
        task_id=task_id,
        owner_id=current.owner_id,
        rating=payload.rating,
        adopted=payload.adopted,
        comment=payload.comment[:2000],
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    emit_event(
        task_id,
        "feedback.received",
        f"用户反馈：{'已采纳' if payload.adopted else '需修改'}"
        + (f"，评分 {payload.rating}" if payload.rating else ""),
        {"rating": payload.rating, "adopted": payload.adopted},
    )
    return feedback


@router.get("/{task_id}/feedback", response_model=list[FeedbackOut])
def list_feedback(
    task_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskFeedback]:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    return list(
        db.scalars(
            select(TaskFeedback)
            .where(TaskFeedback.task_id == task_id)
            .order_by(TaskFeedback.id)
        ).all()
    )


@router.get("/{task_id}/artifacts/{artifact_id}/download")
def download_artifact(
    task_id: str,
    artifact_id: str,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    _require_access(task, current)
    artifact = db.scalar(
        select(Artifact).where(
            Artifact.id == artifact_id,
            Artifact.task_id == task_id,
        )
    )
    if artifact is None:
        raise HTTPException(status_code=404, detail="产物不存在")
    settings = get_settings()
    path = (settings.data_dir / artifact.path).resolve()
    task_dir = (settings.artifacts_dir / task_id).resolve()
    if not is_within(path, task_dir) or not path.is_file():
        raise HTTPException(status_code=404, detail="产物文件不存在")
    return FileResponse(path, media_type=artifact.mime, filename=artifact.name)
