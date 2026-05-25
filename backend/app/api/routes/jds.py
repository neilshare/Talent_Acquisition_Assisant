"""JD 管理 API"""

import asyncio
import logging
import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, UploadFile
from sqlalchemy import case, delete as sa_delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal, get_session
from app.middleware.auth import require_auth
from app.services.search import _serialize_embedding
from app.models.db import JDChunk, JobDescription, MatchResult
from app.models.schemas import (
    JDCreateRequest,
    JDResponse,
    JDUpdateRequest,
    JDVacancySummaryResponse,
    ParsedJD,
)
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
    if len(file_bytes) > 5 * 1024 * 1024:
        raise HTTPException(400, "文件大小不能超过 5 MB")

    try:
        extract_start = time.perf_counter()
        text, _ = extract_text(filename, file_bytes)
        logger.info("JD 文本抽取完成，耗时 %.2fs", time.perf_counter() - extract_start)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.error(f"文件解析失败: {e}")
        raise HTTPException(500, "文件解析失败，请检查文件是否损坏")

    return {"text": text, "filename": filename}


@router.post("/create", response_model=JDResponse)
async def create_jd(
    background_tasks: BackgroundTasks,
    req: JDCreateRequest,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """创建职位描述"""
    # 1. 先存最小记录，再把慢任务放到后台
    jd = JobDescription(
        title=req.title,
        raw_text=req.raw_text,
        structured_data=ParsedJD(title=req.title, department=req.department, location=req.location).model_dump(),
        department=req.department,
        location=req.location,
        vacancy_count=req.vacancy_count,
    )
    session.add(jd)
    await session.flush()

    await session.commit()

    background_tasks.add_task(
        _process_jd_ingest,
        str(jd.id),
        req.raw_text,
        req.title,
        req.department,
        req.location,
    )

    return JDResponse(
        id=jd.id,
        title=jd.title,
        raw_text=jd.raw_text,
        department=jd.department,
        location=jd.location,
        vacancy_count=jd.vacancy_count,
        status=jd.status,
        structured_data=ParsedJD(title=req.title, department=req.department, location=req.location),
        created_at=jd.created_at,
    )


@router.get("", response_model=list[JDResponse])
async def list_jds(
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """获取 JD 列表"""
    offset = (page - 1) * page_size
    query = select(JobDescription)
    if status is not None:
        query = query.where(JobDescription.status == status)
    query = query.order_by(JobDescription.created_at.desc()).offset(offset).limit(page_size)
    result = await session.execute(query)
    jds = result.scalars().all()

    return [
        JDResponse(
            id=jd.id,
            title=jd.title,
            department=jd.department or "",
            location=jd.location or "",
            vacancy_count=jd.vacancy_count,
            status=jd.status,
            structured_data=ParsedJD(**jd.structured_data) if jd.structured_data else None,
            created_at=jd.created_at,
        )
        for jd in jds
    ]


@router.get("/vacancies/summary", response_model=JDVacancySummaryResponse)
async def get_jd_vacancy_summary(
    session: AsyncSession = Depends(get_session),
):
    """汇总开放职位的空缺数"""
    result = await session.execute(
        select(
            func.count(JobDescription.id),
            func.count(JobDescription.vacancy_count),
            func.coalesce(
                func.sum(
                    case(
                        (JobDescription.vacancy_count.is_(None), 1),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(func.sum(JobDescription.vacancy_count), 0),
        ).where(JobDescription.status == "open")
    )
    open_jds, with_count, without_count, total_vacancies = result.one()
    return JDVacancySummaryResponse(
        open_jds=int(open_jds or 0),
        jds_with_vacancy_count=int(with_count or 0),
        jds_without_vacancy_count=int(without_count or 0),
        total_vacancies=int(total_vacancies or 0),
    )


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
        department=jd.department or "",
        location=jd.location or "",
        vacancy_count=jd.vacancy_count,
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
            result_parsed = await asyncio.wait_for(
                deepseek.chat_json(
                    system_prompt=SYSTEM_PROMPT,
                    user_message=USER_MESSAGE_TEMPLATE.format(jd_text=jd.raw_text),
                    model=settings.jd_extract_model,
                    max_tokens=settings.jd_extract_max_tokens,
                ),
                timeout=settings.jd_extract_timeout_seconds,
            )
            from app.services.deepseek_client import coerce_jd_data
            coerced = coerce_jd_data(result_parsed)
            jd.structured_data = ParsedJD(**coerced).model_dump()
        except asyncio.TimeoutError:
            logger.warning(
                "DeepSeek JD 重解析超时（%.1fs），回退到启发式解析",
                settings.jd_extract_timeout_seconds,
            )
            from app.services.fallback_parser import heuristic_parse_jd
            jd.structured_data = heuristic_parse_jd(jd.raw_text).model_dump()
        except Exception as e:
            logger.warning(f"DeepSeek JD 解析失败，回退到启发式解析: {e}")
            from app.services.fallback_parser import heuristic_parse_jd
            jd.structured_data = heuristic_parse_jd(jd.raw_text).model_dump()

        # 重新生成 chunks 和 embeddings
        structured = ParsedJD(**jd.structured_data)
        # 删除旧 chunks
        await session.execute(
            sa_delete(JDChunk).where(JDChunk.jd_id == jd_id)
        )
        chunks = _build_jd_chunks(structured, jd.raw_text)
        if chunks:
            emb_svc = get_embedding_service()
            chunk_texts = [c["chunk_text"] for c in chunks]
            try:
                embeddings = emb_svc.encode(chunk_texts)
            except Exception as e:
                logger.warning(f"Embedding 生成失败，跳过向量化: {e}")
                embeddings = [None] * len(chunks)
            for i, chunk in enumerate(chunks):
                session.add(JDChunk(
                    jd_id=jd.id,
                    chunk_type=chunk["chunk_type"],
                    chunk_text=chunk["chunk_text"],
                    embedding=_serialize_embedding(embeddings[i]) if embeddings[i] is not None else None,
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
        vacancy_count=jd.vacancy_count,
        status=jd.status,
        structured_data=ParsedJD(**jd.structured_data) if jd.structured_data else None,
        created_at=jd.created_at,
    )


@router.delete("/{jd_id}", status_code=204)
async def delete_jd(
    jd_id: str,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """删除职位描述"""
    result = await session.execute(
        select(JobDescription).where(JobDescription.id == jd_id)
    )
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD 不存在")

    await session.execute(
        sa_delete(MatchResult).where(MatchResult.jd_id == jd_id)
    )
    await session.delete(jd)
    await session.commit()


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


async def _process_jd_ingest(jd_id: str, raw_text: str, title: str, department: str, location: str) -> None:
    """后台补全 JD 解析和 embedding。"""
    try:
        parse_start = time.perf_counter()
        logger.info(
            "开始 JD 结构化解析: model=%s timeout=%.1fs max_tokens=%s text_len=%d jd_id=%s",
            settings.jd_extract_model,
            settings.jd_extract_timeout_seconds,
            settings.jd_extract_max_tokens,
            len(raw_text),
            jd_id,
        )
        try:
            result = await asyncio.wait_for(
                deepseek.chat_json(
                    system_prompt=SYSTEM_PROMPT,
                    user_message=USER_MESSAGE_TEMPLATE.format(jd_text=raw_text),
                    model=settings.jd_extract_model,
                    max_tokens=settings.jd_extract_max_tokens,
                ),
                timeout=settings.jd_extract_timeout_seconds,
            )
            from app.services.deepseek_client import coerce_jd_data
            coerced = coerce_jd_data(result)
            structured_data = ParsedJD(**coerced)
        except asyncio.TimeoutError:
            logger.warning(
                "DeepSeek JD 后台解析超时（%.1fs），回退到启发式解析",
                settings.jd_extract_timeout_seconds,
            )
            from app.services.fallback_parser import heuristic_parse_jd
            structured_data = heuristic_parse_jd(raw_text)
            structured_data.title = title or structured_data.title
            structured_data.department = department or structured_data.department
            structured_data.location = location or structured_data.location
        except Exception as e:
            logger.warning(f"DeepSeek JD 后台解析失败，回退到启发式解析: {e}")
            from app.services.fallback_parser import heuristic_parse_jd
            structured_data = heuristic_parse_jd(raw_text)
            structured_data.title = title or structured_data.title
            structured_data.department = department or structured_data.department
            structured_data.location = location or structured_data.location
        logger.info("JD 后台解析完成，耗时 %.2fs", time.perf_counter() - parse_start)

        chunks = _build_jd_chunks(structured_data, raw_text)
        embeddings = []
        if chunks:
            emb_svc = get_embedding_service()
            chunk_texts = [c["chunk_text"] for c in chunks]
            try:
                embed_start = time.perf_counter()
                embeddings = emb_svc.encode(chunk_texts)
                logger.info("JD 后台 embedding 完成，耗时 %.2fs", time.perf_counter() - embed_start)
            except Exception as e:
                logger.warning(f"JD 后台 embedding 失败，跳过向量化: {e}")
                embeddings = [None] * len(chunks)

        async with AsyncSessionLocal() as bg_session:
            result = await bg_session.execute(select(JobDescription).where(JobDescription.id == jd_id))
            jd = result.scalar_one_or_none()
            if not jd:
                return

            jd.structured_data = structured_data.model_dump()
            await bg_session.execute(sa_delete(JDChunk).where(JDChunk.jd_id == jd_id))

            for i, chunk in enumerate(chunks):
                emb = embeddings[i] if i < len(embeddings) else None
                bg_session.add(JDChunk(
                    jd_id=jd.id,
                    chunk_type=chunk["chunk_type"],
                    chunk_text=chunk["chunk_text"],
                    embedding=_serialize_embedding(emb) if emb is not None else None,
                ))

            await bg_session.commit()
    except Exception as e:
        logger.error(f"JD 后台处理失败: {e}")
