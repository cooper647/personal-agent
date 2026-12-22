from __future__ import annotations

import re
import shutil
import uuid
import zipfile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_db, require_auth
from app.api.uploads import read_upload_limited
from app.config import Settings, get_settings
from app.core.security import extract_zip_safely, scan_user_skill
from app.models import SkillRecord, utcnow_iso
from app.schemas import SkillOut, SkillToggle
from app.services.runtime import get_registry, reload_registry
from app.skills.registry import parse_skill_markdown

router = APIRouter(
    prefix="/api/skills",
    tags=["skills"],
    dependencies=[Depends(require_auth)],
)


class SkillUploadError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def _process_skill_zip(data: bytes, settings: Settings) -> str:
    tmp_dir = settings.data_dir / "tmp" / uuid.uuid4().hex
    tmp_dir.mkdir(parents=True, exist_ok=True)
    zip_path = tmp_dir / "skill.zip"
    zip_path.write_bytes(data)
    try:
        extract_dir = tmp_dir / "extract"
        try:
            extract_zip_safely(zip_path, extract_dir)
        except (ValueError, OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
            raise SkillUploadError(f"技能包不合法：{exc}") from exc
        candidates = list(extract_dir.rglob("SKILL.md"))
        if not candidates:
            raise SkillUploadError("技能包缺少 SKILL.md")
        skill_md = min(candidates, key=lambda item: len(item.relative_to(extract_dir).parts))
        skill_dir = skill_md.parent
        manifest = parse_skill_markdown(skill_md)
        if manifest is None or not manifest.description:
            raise SkillUploadError("SKILL.md 缺少合法的 frontmatter 或 description")
        if not re.match(r"^[a-z][a-z0-9_]{1,60}$", manifest.name):
            raise SkillUploadError("技能名只能包含小写字母、数字和下划线")
        if not (skill_dir / "skill.py").exists():
            raise SkillUploadError("技能包缺少 skill.py")
        try:
            scan_user_skill(skill_dir)
        except ValueError as exc:
            raise SkillUploadError(str(exc)) from exc
        if (settings.builtin_skills_dir / manifest.name).exists():
            raise SkillUploadError(
                f"技能名与内置技能冲突：{manifest.name}", status_code=409
            )
        target = settings.user_skills_dir / manifest.name
        if target.exists():
            raise SkillUploadError(f"技能已存在：{manifest.name}", status_code=409)
        shutil.copytree(skill_dir, target)
        reload_registry()
        return manifest.name
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("", response_model=list[SkillOut])
def list_skills(db: Session = Depends(get_db)) -> list[SkillRecord]:
    return list(
        db.scalars(
            select(SkillRecord).order_by(SkillRecord.source, SkillRecord.name)
        ).all()
    )


@router.patch("/{skill_id}", response_model=SkillOut)
def toggle_skill(
    skill_id: str,
    payload: SkillToggle,
    db: Session = Depends(get_db),
) -> SkillRecord:
    record = db.get(SkillRecord, skill_id)
    if record is None:
        raise HTTPException(status_code=404, detail="技能不存在")
    record.enabled = payload.enabled
    record.updated_at = utcnow_iso()
    db.commit()
    db.refresh(record)
    manifest = get_registry().get(record.name)
    if manifest is not None:
        manifest.enabled = payload.enabled
    return record


@router.post("/upload", response_model=SkillOut, status_code=201)
async def upload_skill(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> SkillRecord:
    settings = get_settings()
    if not settings.allow_user_skills:
        raise HTTPException(
            status_code=403,
            detail=(
                "用户技能执行未开启。请设置 AGENT_ALLOW_USER_SKILLS=true，"
                "并确保已在容器/独立环境中运行本服务。"
            ),
        )
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="请上传 zip 格式的技能包")
    data = await read_upload_limited(file, settings.max_upload_mb * 1024 * 1024)
    if not data:
        raise HTTPException(status_code=400, detail="上传文件为空")
    try:
        name = await run_in_threadpool(_process_skill_zip, data, settings)
    except SkillUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    record = db.scalar(select(SkillRecord).where(SkillRecord.name == name))
    if record is None:
        raise HTTPException(status_code=500, detail="技能注册失败")
    record.enabled = True
    record.updated_at = utcnow_iso()
    db.commit()
    db.refresh(record)
    return record
