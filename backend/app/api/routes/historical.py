"""历史入职管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.middleware.auth import require_auth
from app.models.db import CandidateOutcome, HistoricalHire, JobDescription, Resume
from app.models.schemas import HistoricalHireCreate, HistoricalHireResponse

router = APIRouter()


@router.post("", response_model=HistoricalHireResponse)
async def create_historical_hire(
    req: HistoricalHireCreate,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """标记一条历史成功入职记录"""
    # 验证 JD 存在
    jd_result = await session.execute(
        select(JobDescription).where(JobDescription.id == req.jd_id)
    )
    jd = jd_result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD 不存在")

    # 验证简历存在
    resume_result = await session.execute(
        select(Resume).where(Resume.id == req.resume_id)
    )
    resume = resume_result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "简历不存在")

    outcome_result = await session.execute(
        select(CandidateOutcome)
        .where(CandidateOutcome.jd_id == req.jd_id)
        .where(CandidateOutcome.resume_id == req.resume_id)
    )
    if outcome_result.scalar_one_or_none():
        raise HTTPException(409, "Outcome already exists for this JD and resume")

    # 创建历史入职记录
    hh = HistoricalHire(
        jd_id=req.jd_id,
        resume_id=req.resume_id,
        hire_date=req.hire_date,
        performance_rating=req.performance_rating,
        source=req.source,
    )
    session.add(hh)
    session.add(CandidateOutcome(
        jd_id=req.jd_id,
        resume_id=req.resume_id,
        outcome="hired",
        reason=req.performance_rating,
        decision_date=req.hire_date,
        source=req.source,
    ))

    # 更新简历状态为已入职
    resume.status = "hired"

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "该简历在此职位上已有历史入职记录")

    return HistoricalHireResponse(
        id=hh.id,
        jd_id=hh.jd_id,
        jd_title=jd.title,
        resume_id=hh.resume_id,
        hire_date=hh.hire_date,
        performance_rating=hh.performance_rating,
        source=hh.source,
        created_at=hh.created_at,
    )


@router.get("", response_model=list[HistoricalHireResponse])
async def list_historical_hires(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """获取历史入职记录列表"""
    offset = (page - 1) * page_size
    result = await session.execute(
        select(HistoricalHire, JobDescription.title)
        .join(JobDescription, HistoricalHire.jd_id == JobDescription.id)
        .order_by(HistoricalHire.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    rows = result.all()

    return [
        HistoricalHireResponse(
            id=row[0].id,
            jd_id=row[0].jd_id,
            jd_title=row[1],
            resume_id=row[0].resume_id,
            hire_date=row[0].hire_date,
            performance_rating=row[0].performance_rating,
            source=row[0].source,
            created_at=row[0].created_at,
        )
        for row in rows
    ]


@router.delete("/{hh_id}")
async def delete_historical_hire(
    hh_id: str,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """删除历史入职记录；若简历无其他入职记录则恢复为 candidate 状态"""
    result = await session.execute(
        select(HistoricalHire).where(HistoricalHire.id == hh_id)
    )
    hh = result.scalar_one_or_none()
    if not hh:
        raise HTTPException(404, "历史入职记录不存在")

    resume_id = hh.resume_id
    jd_id = hh.jd_id

    await session.delete(hh)
    outcome_result = await session.execute(
        select(CandidateOutcome)
        .where(CandidateOutcome.jd_id == jd_id)
        .where(CandidateOutcome.resume_id == resume_id)
        .where(CandidateOutcome.outcome == "hired")
    )
    outcome = outcome_result.scalar_one_or_none()
    if outcome:
        await session.delete(outcome)
    await session.flush()

    # 检查该简历是否还有其他历史入职记录
    remaining = await session.execute(
        select(HistoricalHire).where(HistoricalHire.resume_id == resume_id)
    )
    if not remaining.scalar_one_or_none():
        resume_result = await session.execute(
            select(Resume).where(Resume.id == resume_id)
        )
        resume = resume_result.scalar_one_or_none()
        if resume and resume.status == "hired":
            resume.status = "candidate"

    await session.commit()
    return {"deleted": str(hh_id)}
