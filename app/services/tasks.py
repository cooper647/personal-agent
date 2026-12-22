"""Background task execution and startup recovery."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.config import get_settings
from app.core.events import emit_event
from app.database import SessionLocal
from app.models import Task, UsageRecord, utcnow_iso
from app.services.runtime import get_orchestrator

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="agent-task")
_TERMINAL = {"succeeded", "failed", "canceled"}


def _mark_failed(task_id: str, message: str) -> None:
    """Last-resort failure path for errors before the orchestrator starts."""
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None or task.status in _TERMINAL:
            return
        task.status = "failed"
        task.error = (message or "未知错误")[:2000]
        task.finished_at = utcnow_iso()
        db.commit()
    emit_event(task_id, "task.failed", f"任务失败：{(message or '未知错误')[:300]}")


def run_task(task_id: str) -> None:
    try:
        get_orchestrator().run(task_id)
    except Exception as exc:  # noqa: BLE001 - setup failures must not leave a queued task
        logger.exception("unhandled orchestrator error for task %s", task_id)
        _mark_failed(task_id, str(exc))


def submit_task(task_id: str) -> None:
    settings = get_settings()
    if settings.sync_tasks:
        run_task(task_id)
        return
    try:
        _executor.submit(run_task, task_id)
    except Exception as exc:  # noqa: BLE001 - e.g. executor already shut down
        logger.exception("failed to submit task %s", task_id)
        _mark_failed(task_id, f"任务提交失败：{exc}")


def recover_stale_tasks() -> int:
    """Mark tasks left queued/running by a previous process as failed."""
    if get_settings().sync_tasks:
        return 0
    recovered = 0
    with SessionLocal() as db:
        tasks = db.scalars(
            select(Task).where(Task.status.in_(["queued", "running"]))
        ).all()
        for task in tasks:
            totals = db.execute(
                select(
                    func.coalesce(func.sum(UsageRecord.total_tokens), 0),
                    func.coalesce(func.sum(UsageRecord.cost), 0.0),
                ).where(UsageRecord.task_id == task.id)
            ).one()
            task.status = "failed"
            task.error = "服务重启，任务中断，请重试"
            task.finished_at = utcnow_iso()
            task.total_tokens = int(totals[0] or 0)
            task.total_cost = round(float(totals[1] or 0.0), 6)
            recovered += 1
        db.commit()
    for task in tasks:
        emit_event(task.id, "task.failed", "服务重启，任务中断，请重试")
    return recovered


def shutdown_executor() -> None:
    _executor.shutdown(wait=False, cancel_futures=True)
