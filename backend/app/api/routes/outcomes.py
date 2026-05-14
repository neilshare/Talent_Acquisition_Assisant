"""Candidate outcome management API."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.middleware.auth import require_auth
from app.models.db import CandidateOutcome, JobDescription, Resume
from app.models.schemas import (
    CandidateOutcomeCreate,
    CandidateOutcomeResponse,
    CandidateOutcomeUpdate,
)

router = APIRouter()


FINAL_OUTCOMES = {"hired", "rejected"}


@router.post("", response_model=CandidateOutcomeResponse)
async def create_candidate_outcome(
    req: CandidateOutcomeCreate,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    jd, resume = await _load_jd_and_resume(session, req.jd_id, req.resume_id)

    outcome = CandidateOutcome(
        jd_id=req.jd_id,
        resume_id=req.resume_id,
        outcome=req.outcome,
        reason=req.reason,
        decision_notes=req.decision_notes,
        decision_date=req.decision_date,
        source=req.source,
    )
    session.add(outcome)
    _sync_resume_status(resume, req.outcome)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Outcome already exists for this JD and resume")

    return _to_response(outcome, jd.title)


@router.get("", response_model=list[CandidateOutcomeResponse])
async def list_candidate_outcomes(
    jd_id: UUID | None = Query(default=None),
    resume_id: UUID | None = Query(default=None),
    outcome: str | None = Query(default=None, pattern="^(hired|rejected|shortlisted|interviewed|withdrawn)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    offset = (page - 1) * page_size
    stmt = (
        select(CandidateOutcome, JobDescription.title)
        .join(JobDescription, CandidateOutcome.jd_id == JobDescription.id)
        .order_by(CandidateOutcome.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    if jd_id:
        stmt = stmt.where(CandidateOutcome.jd_id == jd_id)
    if resume_id:
        stmt = stmt.where(CandidateOutcome.resume_id == resume_id)
    if outcome:
        stmt = stmt.where(CandidateOutcome.outcome == outcome)

    result = await session.execute(stmt)
    return [_to_response(row[0], row[1]) for row in result.fetchall()]


@router.patch("/{outcome_id}", response_model=CandidateOutcomeResponse)
async def update_candidate_outcome(
    outcome_id: UUID,
    req: CandidateOutcomeUpdate,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    result = await session.execute(
        select(CandidateOutcome, JobDescription.title, Resume)
        .join(JobDescription, CandidateOutcome.jd_id == JobDescription.id)
        .join(Resume, CandidateOutcome.resume_id == Resume.id)
        .where(CandidateOutcome.id == outcome_id)
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(404, "Candidate outcome not found")

    outcome, jd_title, resume = row
    update_data = req.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(outcome, key, value)

    if "outcome" in update_data:
        _sync_resume_status(resume, outcome.outcome)

    await session.commit()
    return _to_response(outcome, jd_title)


@router.delete("/{outcome_id}")
async def delete_candidate_outcome(
    outcome_id: UUID,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    result = await session.execute(
        select(CandidateOutcome).where(CandidateOutcome.id == outcome_id)
    )
    outcome = result.scalar_one_or_none()
    if not outcome:
        raise HTTPException(404, "Candidate outcome not found")

    resume_id = outcome.resume_id
    await session.delete(outcome)
    await session.flush()

    remaining = await session.execute(
        select(CandidateOutcome)
        .where(CandidateOutcome.resume_id == resume_id)
        .where(CandidateOutcome.outcome.in_(FINAL_OUTCOMES))
    )
    if not remaining.scalar_one_or_none():
        resume_result = await session.execute(select(Resume).where(Resume.id == resume_id))
        resume = resume_result.scalar_one_or_none()
        if resume and resume.status in FINAL_OUTCOMES:
            resume.status = "candidate"

    await session.commit()
    return {"deleted": str(outcome_id)}


async def _load_jd_and_resume(
    session: AsyncSession, jd_id: UUID, resume_id: UUID
) -> tuple[JobDescription, Resume]:
    jd_result = await session.execute(
        select(JobDescription).where(JobDescription.id == jd_id)
    )
    jd = jd_result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD not found")

    resume_result = await session.execute(select(Resume).where(Resume.id == resume_id))
    resume = resume_result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "Resume not found")

    return jd, resume


def _sync_resume_status(resume: Resume, outcome: str) -> None:
    if outcome == "hired":
        resume.status = "hired"
    elif outcome == "rejected":
        resume.status = "rejected"


def _to_response(outcome: CandidateOutcome, jd_title: str) -> CandidateOutcomeResponse:
    return CandidateOutcomeResponse(
        id=outcome.id,
        jd_id=outcome.jd_id,
        jd_title=jd_title,
        resume_id=outcome.resume_id,
        outcome=outcome.outcome,
        reason=outcome.reason or "",
        decision_notes=outcome.decision_notes or "",
        decision_date=outcome.decision_date,
        source=outcome.source or "",
        created_at=outcome.created_at,
    )
