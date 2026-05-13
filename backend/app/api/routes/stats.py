"""仪表盘统计 API"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models.db import JobDescription, MatchResult, Resume

router = APIRouter(tags=["仪表盘"])


@router.get("")
async def get_stats(session: AsyncSession = Depends(get_session)):
    """获取仪表盘总览统计数据"""
    total_jds_result = await session.execute(select(func.count(JobDescription.id)))
    total_jds = total_jds_result.scalar() or 0

    open_jds_result = await session.execute(
        select(func.count(JobDescription.id)).where(JobDescription.status == "open")
    )
    open_jds = open_jds_result.scalar() or 0

    total_resumes_result = await session.execute(select(func.count(Resume.id)))
    total_resumes = total_resumes_result.scalar() or 0

    hired_result = await session.execute(
        select(func.count(Resume.id)).where(Resume.status == "hired")
    )
    hired_count = hired_result.scalar() or 0

    total_matches_result = await session.execute(select(func.count(MatchResult.id)))
    total_matches = total_matches_result.scalar() or 0

    match_success_rate = (hired_count / total_resumes) if total_resumes > 0 else None

    # 构建最近动态
    recent_activities: list[dict] = []

    recent_jds = await session.execute(
        select(JobDescription.title, JobDescription.created_at)
        .order_by(JobDescription.created_at.desc())
        .limit(3)
    )
    for title, created_at in recent_jds:
        recent_activities.append({
            "type": "jd_created",
            "timestamp": created_at.replace(tzinfo=timezone.utc).isoformat(),
            "description": f"创建了「{title}」职位",
        })

    recent_resumes = await session.execute(
        select(Resume.original_filename, Resume.created_at)
        .order_by(Resume.created_at.desc())
        .limit(3)
    )
    for filename, created_at in recent_resumes:
        recent_activities.append({
            "type": "resume_uploaded",
            "timestamp": created_at.replace(tzinfo=timezone.utc).isoformat(),
            "description": f"上传了简历",
        })

    recent_activities.sort(key=lambda a: a["timestamp"], reverse=True)
    recent_activities = recent_activities[:10]

    return {
        "total_jds": total_jds,
        "open_jds": open_jds,
        "total_resumes": total_resumes,
        "hired_count": hired_count,
        "total_matches": total_matches,
        "match_success_rate": match_success_rate,
        "recent_activities": recent_activities,
    }
