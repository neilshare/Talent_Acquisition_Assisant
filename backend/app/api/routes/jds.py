"""JD 管理 API"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.middleware.auth import require_auth
from app.services.search import _serialize_embedding
from app.models.db import JDChunk, JobDescription
from app.models.schemas import JDCreateRequest, JDResponse, JDUpdateRequest, ParsedJD
from app.services.embedding import get_embedding_service
from app.services.deepseek_client import deepseek
from app.services.parser import extract_text
from app.prompts.jd_extract import SYSTEM_PROMPT, USER_MESSAGE_TEMPLATE

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/parse-file")
async def parse_jd_file(
    file: UploadFile,
    _: bool = Depends(require_auth),
):
    """从上传的文件中提取 JD 文本"""
    allowed_extensions = {".txt", ".docx"}
    filename = file.filename or "unknown"

    ext = filename.lower()
    if not any(ext.endswith(e) for e in allowed_extensions):
        raise HTTPException(400, f"不支持的文件格式，仅支持 {', '.join(allowed_extensions)}")

    file_bytes = await file.read()

    try:
        text, _ = extract_text(filename, file_bytes)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.error(f"文件解析失败: {e}")
        raise HTTPException(500, "文件解析失败，请检查文件是否损坏")

    return {"text": text, "filename": filename}


@router.post("/create", response_model=JDResponse)
async def create_jd(
    req: JDCreateRequest,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """创建职位描述"""
    # 1. 调用 DeepSeek 提取结构化需求
    try:
        result = await deepseek.chat_json(
            system_prompt=SYSTEM_PROMPT,
            user_message=USER_MESSAGE_TEMPLATE.format(jd_text=req.raw_text),
        )
        structured_data = ParsedJD(**result)
    except Exception as e:
        logger.warning(f"DeepSeek JD 解析失败: {e}")
        structured_data = ParsedJD(title=req.title)

    # 2. 存储 JD
    jd = JobDescription(
        title=req.title,
        raw_text=req.raw_text,
        structured_data=structured_data.model_dump(),
        department=req.department,
        location=req.location,
    )
    session.add(jd)
    await session.flush()

    # 3. 分块并向量化
    chunks = _build_jd_chunks(structured_data, req.raw_text)
    if chunks:
        emb_svc = get_embedding_service()
        chunk_texts = [c["chunk_text"] for c in chunks]
        embeddings = emb_svc.encode(chunk_texts)

        for i, chunk in enumerate(chunks):
            session.add(JDChunk(
                jd_id=jd.id,
                chunk_type=chunk["chunk_type"],
                chunk_text=chunk["chunk_text"],
                embedding=embeddings[i],
            ))

    await session.commit()

    return JDResponse(
        id=jd.id,
        title=jd.title,
        raw_text=jd.raw_text,
        department=jd.department,
        location=jd.location,
        status=jd.status,
        structured_data=structured_data,
        created_at=jd.created_at,
    )


@router.get("", response_model=list[JDResponse])
async def list_jds(
    status: str = Query(default="open", pattern="^(open|closed)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """获取 JD 列表"""
    offset = (page - 1) * page_size
    result = await session.execute(
        select(JobDescription)
        .where(JobDescription.status == status)
        .order_by(JobDescription.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    jds = result.scalars().all()

    return [
        JDResponse(
            id=jd.id,
            title=jd.title,
            department=jd.department,
            location=jd.location,
            status=jd.status,
            structured_data=ParsedJD(**jd.structured_data) if jd.structured_data else None,
            created_at=jd.created_at,
        )
        for jd in jds
    ]


@router.get("/{jd_id}", response_model=JDResponse)
async def get_jd(
    jd_id: str,
    session: AsyncSession = Depends(get_session),
):
    """获取 JD 详情"""
    result = await session.execute(
        select(JobDescription).where(JobDescription.id == jd_id)
    )
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD 不存在")

    return JDResponse(
        id=jd.id,
        title=jd.title,
        raw_text=jd.raw_text,
        department=jd.department,
        location=jd.location,
        status=jd.status,
        structured_data=ParsedJD(**jd.structured_data) if jd.structured_data else None,
        created_at=jd.created_at,
    )


@router.patch("/{jd_id}", response_model=JDResponse)
async def update_jd(
    jd_id: str,
    req: JDUpdateRequest,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """编辑职位描述，raw_text 变更时重新解析"""
    result = await session.execute(
        select(JobDescription).where(JobDescription.id == jd_id)
    )
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD 不存在")

    updates = req.model_dump(exclude_unset=True)

    # 如果 raw_text 有变更，重新调用 DeepSeek 解析
    if "raw_text" in updates:
        jd.raw_text = updates.pop("raw_text")
        try:
            result_parsed = await deepseek.chat_json(
                system_prompt=SYSTEM_PROMPT,
                user_message=USER_MESSAGE_TEMPLATE.format(jd_text=jd.raw_text),
            )
            jd.structured_data = ParsedJD(**result_parsed).model_dump()
        except Exception as e:
            logger.warning(f"DeepSeek JD 解析失败: {e}")
            jd.structured_data = ParsedJD(title=jd.title).model_dump()

        # 重新生成 chunks 和 embeddings
        structured = ParsedJD(**jd.structured_data)
        await session.execute(
            select(JDChunk).where(JDChunk.jd_id == jd_id)
        )
        # 删除旧 chunks
        from sqlalchemy import delete as sa_delete
        await session.execute(
            sa_delete(JDChunk).where(JDChunk.jd_id == jd_id)
        )
        chunks = _build_jd_chunks(structured, jd.raw_text)
        if chunks:
            emb_svc = get_embedding_service()
            chunk_texts = [c["chunk_text"] for c in chunks]
            embeddings = emb_svc.encode(chunk_texts)
            for i, chunk in enumerate(chunks):
                session.add(JDChunk(
                    jd_id=jd.id,
                    chunk_type=chunk["chunk_type"],
                    chunk_text=chunk["chunk_text"],
                    embedding=_serialize_embedding(embeddings[i]),
                ))

    # 更新其他字段
    for key, value in updates.items():
        setattr(jd, key, value)

    await session.commit()
    await session.refresh(jd)

    return JDResponse(
        id=jd.id,
        title=jd.title,
        raw_text=jd.raw_text,
        department=jd.department,
        location=jd.location,
        status=jd.status,
        structured_data=ParsedJD(**jd.structured_data) if jd.structured_data else None,
        created_at=jd.created_at,
    )


def _build_jd_chunks(data: ParsedJD, raw_text: str) -> list[dict]:
    """将 JD 拆分为文本块"""
    chunks = []

    # 完整 JD 文本
    chunks.append({"chunk_type": "full", "chunk_text": raw_text[:4000]})

    # 技能要求
    req_skills = [f"{s.skill}" + (f" ({s.min_years}年)" if s.min_years else "")
                  for s in data.required_skills]
    pref_skills = [s.skill for s in data.preferred_skills]
    req_text = "必备技能：" + "、".join(req_skills) if req_skills else ""
    if pref_skills:
        req_text += "；加分项：" + "、".join(pref_skills)
    if req_text:
        chunks.append({"chunk_type": "requirements", "chunk_text": req_text[:2000]})

    # 职责
    if data.responsibilities_summary:
        chunks.append({
            "chunk_type": "responsibilities",
            "chunk_text": "职责：" + "；".join(data.responsibilities_summary),
        })

    return chunks
