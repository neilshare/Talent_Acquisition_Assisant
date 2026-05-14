"""简历管理 API"""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Security, UploadFile, File
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.config import settings
from app.middleware.auth import require_auth, security_scheme
from app.services.search import _serialize_embedding
from app.models.db import Resume, ResumeChunk, ResumePII
from app.models.schemas import (
    ParsedResume,
    ResumeBrief,
    ResumeDetail,
    ResumeStatusUpdate,
    ResumeUploadResponse,
)
from app.services.parser import extract_text
from app.services.embedding import get_embedding_service
from app.services.pii import pii_service
from app.services.deepseek_client import deepseek
from app.prompts.resume_extract import SYSTEM_PROMPT, USER_MESSAGE_TEMPLATE

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/upload", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """上传简历文件，解析并存储"""
    # 1. 验证文件类型
    filename = file.filename or "unknown"
    if not any(filename.lower().endswith(ext) for ext in (".pdf", ".docx", ".txt")):
        raise HTTPException(400, "仅支持 PDF、DOCX、TXT 格式")

    # 2. 读取文件并提取文本
    file_bytes = await file.read()
    try:
        raw_text, source_hash = extract_text(filename, file_bytes)
    except ValueError as e:
        raise HTTPException(400, str(e))

    # 3. 检查是否已存在（基于文件哈希去重）
    existing = await session.execute(
        select(Resume).where(Resume.source_hash == source_hash)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(409, "该文件已上传过（文件内容重复）")

    # 4. PII 识别与脱敏
    redacted_text, pii_data = pii_service.redact_pii(raw_text)

    # 5. 调用 DeepSeek 提取结构化信息（在 DB 写操作之前）
    try:
        result = await deepseek.chat_json(
            system_prompt=SYSTEM_PROMPT,
            user_message=USER_MESSAGE_TEMPLATE.format(resume_text=redacted_text),
        )
        structured_data = ParsedResume(**result)
        parse_confidence = _calc_parse_confidence(structured_data)
    except Exception as e:
        logger.warning(f"DeepSeek 简历解析失败，使用空结构: {e}")
        structured_data = ParsedResume()
        parse_confidence = 0.0

    # 6. 预建文本块和向量（在 DB 事务之前）
    chunks = _build_chunks(None, structured_data, raw_text)
    embeddings = []
    if chunks:
        emb_svc = get_embedding_service()
        chunk_texts = [c["chunk_text"] for c in chunks]
        embeddings = emb_svc.encode(chunk_texts)

    # 7. 存储到数据库（短事务）
    resume = Resume(
        source_hash=source_hash,
        original_filename=filename,
        raw_text=raw_text,
        structured_data=structured_data.model_dump(),
        parse_confidence=parse_confidence,
    )
    session.add(resume)
    await session.flush()

    resume_pii = ResumePII(
        resume_id=resume.id,
        encrypted_name=pii_service.encrypt(pii_data.get("name")),
        encrypted_email=pii_service.encrypt(pii_data.get("email")),
        encrypted_phone=pii_service.encrypt(pii_data.get("phone")),
        encrypted_address=pii_service.encrypt(pii_data.get("address")),
    )
    session.add(resume_pii)

    for i, chunk in enumerate(chunks):
        session.add(ResumeChunk(
            resume_id=resume.id,
            chunk_type=chunk["chunk_type"],
            chunk_text=chunk["chunk_text"],
            embedding=_serialize_embedding(embeddings[i]) if i < len(embeddings) else None,
        ))

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "该文件已上传过（文件内容重复）")

    return ResumeUploadResponse(
        resume_id=resume.id,
        filename=filename,
        parse_confidence=parse_confidence,
        structured_data=structured_data,
    )


@router.get("", response_model=list[ResumeBrief])
async def list_resumes(
    status: str = Query(default="candidate", pattern="^(candidate|hired|rejected)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """获取简历列表（脱敏）"""
    offset = (page - 1) * page_size
    result = await session.execute(
        select(Resume)
        .where(Resume.status == status)
        .order_by(Resume.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    resumes = result.scalars().all()
    return [
        ResumeBrief(
            id=r.id,
            original_filename=r.original_filename,
            most_recent_title=(r.structured_data or {}).get("most_recent_title", ""),
            seniority_level=(r.structured_data or {}).get("seniority_level", ""),
            total_years_experience=(r.structured_data or {}).get("total_years_experience"),
            skills=[s.get("name", "") for s in (r.structured_data or {}).get("skills", [])],
            status=r.status,
            created_at=r.created_at,
        )
        for r in resumes
    ]


@router.get("/{resume_id}", response_model=ResumeDetail)
async def get_resume(
    resume_id: str,
    show_pii: bool = False,
    session: AsyncSession = Depends(get_session),
    credentials: HTTPAuthorizationCredentials | None = Security(security_scheme),
):
    """获取简历详情"""
    if show_pii:
        auth_ok = False
        if settings.auth_api_key and credentials:
            auth_ok = credentials.credentials == settings.auth_api_key
        elif not settings.auth_api_key:
            auth_ok = True
        if not auth_ok:
            raise HTTPException(403, "查看原始简历需要认证")

    result = await session.execute(
        select(Resume).where(Resume.id == resume_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "简历不存在")

    structured = None
    if resume.structured_data:
        try:
            structured = ParsedResume(**resume.structured_data)
        except Exception:
            pass

    detail = ResumeDetail(
        id=resume.id,
        original_filename=resume.original_filename,
        raw_text=resume.raw_text if show_pii else "",
        structured_data=structured,
        status=resume.status,
        parse_confidence=resume.parse_confidence,
        has_pii_access=show_pii,
        created_at=resume.created_at,
    )
    return detail


@router.delete("/{resume_id}")
async def delete_resume(
    resume_id: str,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """删除简历及其关联数据（PII、chunks、outcomes）"""
    result = await session.execute(
        select(Resume).where(Resume.id == resume_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "简历不存在")

    await session.delete(resume)
    await session.commit()
    return {"deleted": str(resume_id)}


@router.patch("/{resume_id}/status")
async def update_resume_status(
    resume_id: str,
    update: ResumeStatusUpdate,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """更新简历状态（候选/已入职/已淘汰）"""
    result = await session.execute(
        select(Resume).where(Resume.id == resume_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "简历不存在")

    resume.status = update.status
    await session.commit()
    return {"resume_id": str(resume_id), "status": update.status}


def _calc_parse_confidence(data: ParsedResume) -> float:
    """根据必填字段填充率计算解析置信度"""
    score = 0.0
    weight = 0.0

    fields_weighted = [
        (1.0, len(data.summary.strip()) > 20),
        (1.0, len(data.skills) > 0),
        (0.5, len(data.work_experiences) > 0),
        (0.5, len(data.education) > 0 and any(e.degree or e.school for e in data.education)),
    ]

    for w, filled in fields_weighted:
        weight += w
        if filled:
            score += w

    return round(score / weight, 2) if weight > 0 else 0.0


def _build_chunks(resume_id: str | None, data: ParsedResume, raw_text: str) -> list[dict]:
    """将结构化简历数据拆分为文本块。始终包含 raw_text 块以确保可搜索性。"""
    chunks = []

    # 始终创建 raw_text 块作为后备（前 4000 字符）
    if raw_text:
        chunks.append({"chunk_type": "raw_text", "chunk_text": raw_text[:4000]})

    if data.summary:
        chunks.append({"chunk_type": "summary", "chunk_text": data.summary[:2000]})

    skill_text = "、".join([s.name for s in data.skills])
    if skill_text:
        chunks.append({"chunk_type": "skills", "chunk_text": f"技能：{skill_text}"})

    for i, exp in enumerate(data.work_experiences):
        exp_text = f"{exp.title} @ {exp.company} ({exp.start_date} - {exp.end_date}): {exp.description}"
        chunks.append({"chunk_type": f"work_exp_{i+1}", "chunk_text": exp_text[:2000]})

    if data.education:
        edu_texts = [f"{e.degree} in {e.field} from {e.school}" for e in data.education]
        chunks.append({"chunk_type": "education", "chunk_text": "；".join(edu_texts)})

    if data.certifications:
        chunks.append({"chunk_type": "certifications", "chunk_text": "证书：" + "、".join(data.certifications)})

    return chunks
