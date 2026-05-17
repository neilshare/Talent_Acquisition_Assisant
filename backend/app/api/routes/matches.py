"""Candidate matching API."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.middleware.auth import require_auth
from app.models.db import JobDescription, MatchResult, Resume, ResumePII
from app.models.schemas import CandidateMatchInfo, MatchRequest, MatchResponse
from app.prompts.match_rank import SYSTEM_PROMPT, USER_MESSAGE_TEMPLATE
from app.services.deepseek_client import deepseek
from app.services.embedding import get_embedding_service
from app.services.pii import pii_service
from app.services.qualification import (
    apply_gate_to_score,
    decision_from_score,
    evaluate_must_have_gates,
)
from app.services.search import get_search_service

logger = logging.getLogger(__name__)
router = APIRouter()

FALLBACK_SKILL_ALIASES: list[tuple[str, list[str]]] = [
    ("ADAS", ["adas", "高级驾驶辅助"]),
    ("规控算法", ["规控", "规划控制", "planning and control"]),
    ("路径规划", ["路径规划", "path planning"]),
    ("速度规划", ["速度规划", "speed planning"]),
    ("轨迹优化", ["轨迹优化", "trajectory optimization"]),
    ("C/C++", ["c/c++", "c++"]),
    ("Python", ["python"]),
    ("MPC", ["mpc"]),
    ("PID", ["pid"]),
    ("LQR", ["lqr"]),
    ("ROS/ROS2", ["ros/ros2", "ros2", "ros"]),
    ("车辆运动学", ["车辆运动学", "kinematics"]),
    ("车辆动力学", ["车辆动力学", "dynamics"]),
    ("嵌入式实时系统", ["嵌入式", "实时系统", "qnx", "rt-linux"]),
    ("ISO 26262", ["iso 26262", "功能安全"]),
    ("HIL", ["hil", "硬件在环"]),
    ("dSPACE", ["dspace"]),
    ("ASPICE", ["aspice"]),
    ("AEB", ["aeb"]),
    ("ACC", ["acc"]),
    ("FCW", ["fcw"]),
    ("毫米波雷达", ["毫米波雷达", "radar"]),
]


@router.post("", response_model=MatchResponse)
async def run_match(
    req: MatchRequest,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    result = await session.execute(
        select(JobDescription).where(JobDescription.id == req.jd_id)
    )
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD not found")

    jd_structured = jd.structured_data or {}
    emb_svc = get_embedding_service()
    search_svc = get_search_service(emb_svc)

    jd_query_text = _build_jd_query_text(jd_structured, jd.raw_text)
    jd_embedding = emb_svc.encode_single(jd_query_text)

    candidates = await search_svc.search_candidates(
        session,
        jd_embedding,
        jd_query_text,
        resume_statuses=req.candidate_statuses or ["candidate"],
    )
    _validate_manual_sample_lists(req.positive_resume_ids, req.negative_resume_ids)
    positive_benchmarks = await _resolve_positive_benchmarks(
        session,
        search_svc,
        jd_embedding,
        req.positive_resume_ids,
    )
    negative_benchmarks = await _resolve_negative_benchmarks(
        session,
        search_svc,
        jd_embedding,
        req.negative_resume_ids,
    )
    benchmarks = positive_benchmarks + negative_benchmarks

    candidate_ids = [c["resume_id"] for c in candidates]
    resume_map: dict[str, Resume] = {}
    candidate_name_map: dict[str, str] = {}
    if candidate_ids:
        resume_result = await session.execute(
            select(Resume).where(Resume.id.in_(candidate_ids))
        )
        resume_map = {str(r.id): r for r in resume_result.scalars()}
        candidate_name_map = await _load_candidate_names(session, candidate_ids)

    candidate_payload, gate_map = _build_candidate_payload(
        candidates, resume_map, jd_structured, jd.raw_text or jd_query_text
    )
    candidates_for_llm = candidates[: min(len(candidates), settings.llm_rank_top_k)]
    candidates_json = candidate_payload[: len(candidates_for_llm)]

    try:
        ranked = await _run_llm_ranking(
            jd_structured=jd_structured,
            positive_benchmarks=positive_benchmarks,
            negative_benchmarks=negative_benchmarks,
            candidate_payload=candidate_payload,
        )
    except asyncio.TimeoutError:
        logger.error(
            "DeepSeek ranking timed out after %.1fs (jd=%s candidates=%d benchmarks=%d)",
            settings.match_rank_timeout_seconds,
            req.jd_id,
            len(candidates),
            len(positive_benchmarks) + len(negative_benchmarks),
        )
        ranked = _build_fallback_ranking(candidates, gate_map)
    except Exception as e:
        logger.error(
            "DeepSeek ranking failed (jd=%s candidates=%d benchmarks=%d): %s",
            req.jd_id,
            len(candidates),
            len(positive_benchmarks) + len(negative_benchmarks),
            e,
        )
        ranked = _build_fallback_ranking(candidates, gate_map)

    ranked = _validate_and_repair_ranking(ranked, candidates, gate_map)

    match_result = MatchResult(
        jd_id=req.jd_id,
        benchmark_jd_ids=[b.get("jd_id") for b in benchmarks],
        benchmark_resume_ids=[b.get("resume_id") for b in benchmarks],
        ranked_results=ranked,
    )
    session.add(match_result)
    await session.commit()

    return _to_match_response(
        match_result=match_result,
        jd_title=jd.title,
        benchmark_titles=[b.get("jd_title", "") for b in benchmarks],
        positive_count=len(positive_benchmarks),
        negative_count=len(negative_benchmarks),
        candidate_names=candidate_name_map,
    )


def _validate_manual_sample_lists(positive_resume_ids: list[str], negative_resume_ids: list[str]) -> None:
    overlap = set(positive_resume_ids) & set(negative_resume_ids)
    if overlap:
        raise HTTPException(422, f"Resume IDs cannot be both positive and negative samples: {sorted(overlap)}")


async def _resolve_positive_benchmarks(
    session: AsyncSession,
    search_svc,
    jd_embedding: list[float],
    positive_resume_ids: list[str],
) -> list[dict]:
    if positive_resume_ids:
        return await _load_manual_benchmarks(session, positive_resume_ids, "hired", "positive")
    return await search_svc.search_outcome_benchmarks(session, jd_embedding, ["hired"])


async def _resolve_negative_benchmarks(
    session: AsyncSession,
    search_svc,
    jd_embedding: list[float],
    negative_resume_ids: list[str],
) -> list[dict]:
    if negative_resume_ids:
        return await _load_manual_benchmarks(session, negative_resume_ids, "rejected", "negative")
    return await search_svc.search_outcome_benchmarks(session, jd_embedding, ["rejected"])


async def _load_manual_benchmarks(
    session: AsyncSession,
    resume_ids: list[str],
    expected_status: str,
    label: str,
) -> list[dict]:
    result = await session.execute(
        select(Resume).where(Resume.id.in_(resume_ids))
    )
    resumes = {str(resume.id): resume for resume in result.scalars()}

    missing_ids = [resume_id for resume_id in resume_ids if resume_id not in resumes]
    if missing_ids:
        raise HTTPException(422, f"Unknown {label} sample resume IDs: {missing_ids}")

    invalid_ids = [
        resume_id for resume_id in resume_ids
        if resumes[resume_id].status != expected_status
    ]
    if invalid_ids:
        raise HTTPException(422, f"{label.capitalize()} sample resumes must have status '{expected_status}': {invalid_ids}")

    return [
        {
            "resume_id": resume_id,
            "jd_id": "",
            "jd_title": "",
            "outcome": expected_status,
            "reason": "manual sample",
            "decision_notes": "",
            "structured_data": resumes[resume_id].structured_data or {},
            "similarity": 1.0,
        }
        for resume_id in resume_ids
    ]


@router.get("", response_model=list[MatchResponse])
async def list_matches(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    offset = (page - 1) * page_size
    result = await session.execute(
        select(MatchResult)
        .order_by(MatchResult.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    match_results = result.scalars().all()

    jd_ids = {mr.jd_id for mr in match_results}
    for mr in match_results:
        for bjd_id in mr.benchmark_jd_ids or []:
            jd_ids.add(str(bjd_id))

    jd_map: dict[str, str] = {}
    if jd_ids:
        jd_result = await session.execute(
            select(JobDescription.id, JobDescription.title).where(JobDescription.id.in_(list(jd_ids)))
        )
        jd_map = {str(row[0]): row[1] for row in jd_result.fetchall()}

    responses = []
    for mr in match_results:
        benchmark_titles = [
            jd_map[str(bjd_id)]
            for bjd_id in (mr.benchmark_jd_ids or [])
            if str(bjd_id) in jd_map
        ]
        responses.append(_to_match_response(
            match_result=mr,
            jd_title=jd_map.get(str(mr.jd_id), ""),
            benchmark_titles=benchmark_titles,
        ))

    return responses


@router.get("/{match_id}", response_model=MatchResponse)
async def get_match_result(
    match_id: str,
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(MatchResult).where(MatchResult.id == match_id)
    )
    mr = result.scalar_one_or_none()
    if not mr:
        raise HTTPException(404, "Match result not found")

    jd_result = await session.execute(
        select(JobDescription).where(JobDescription.id == mr.jd_id)
    )
    jd = jd_result.scalar_one_or_none()

    benchmark_titles = []
    if mr.benchmark_jd_ids:
        bjd_result = await session.execute(
            select(JobDescription.title).where(JobDescription.id.in_(mr.benchmark_jd_ids))
        )
        benchmark_titles = [row[0] for row in bjd_result.fetchall()]

    return _to_match_response(
        match_result=mr,
        jd_title=jd.title if jd else "",
        benchmark_titles=benchmark_titles,
    )


def _build_candidate_payload(
    candidates: list[dict],
    resume_map: dict[str, Resume],
    jd_structured: dict,
    jd_text: str = "",
) -> tuple[list[dict], dict[str, dict]]:
    payload = []
    gate_map = {}
    for candidate in candidates:
        rid = candidate["resume_id"]
        resume = resume_map.get(rid)
        parsed = resume.structured_data if resume and resume.structured_data else {}
        candidate_text = candidate.get("chunk_text", "") or ""
        raw_resume_text = ""
        if resume and isinstance(getattr(resume, "raw_text", ""), str):
            raw_resume_text = resume.raw_text or ""
        gate_result = evaluate_must_have_gates(jd_structured, parsed)
        fallback_analysis = _infer_fallback_skill_analysis(
            jd_structured=jd_structured,
            jd_text=jd_text,
            parsed_resume=parsed,
            candidate_text=candidate_text,
        )
        fallback_skill_names = [item["skill"] for item in fallback_analysis["matched_skills"]]
        resume_excerpt = candidate_text or raw_resume_text[:1200]
        gate_result["fallback_matched_skills"] = fallback_analysis["matched_skills"]
        gate_result["fallback_missing_skills"] = fallback_analysis["missing_skills"]
        gate_result["fallback_strengths"] = fallback_analysis["strengths"]
        gate_result["fallback_gaps"] = fallback_analysis["gaps"]
        gate_map[rid] = gate_result
        payload.append({
            "resume_id": rid,
            "most_recent_title": parsed.get("most_recent_title", ""),
            "total_years_experience": parsed.get("total_years_experience"),
            "seniority_level": parsed.get("seniority_level", ""),
            "skills": [s.get("name", "") for s in parsed.get("skills", [])] or fallback_skill_names,
            "work_summary": _summarize_work(parsed) or resume_excerpt,
            "education": _summarize_education(parsed),
            "certifications": parsed.get("certifications", []),
            "languages": parsed.get("languages", []),
            "industry_domains": parsed.get("industry_domains", []),
            "location": parsed.get("location", ""),
            "resume_evidence_excerpt": resume_excerpt,
            "retrieval_score": round(float(candidate.get("score", 0)), 3),
            "gate_result": {
                k: v for k, v in gate_result.items()
                if not k.startswith("fallback_")
            },
        })
    return payload, gate_map


def _build_benchmark_payload(benchmarks: list[dict]) -> list[dict]:
    payload = []
    for benchmark in benchmarks:
        data = benchmark.get("structured_data") or {}
        payload.append({
            "jd_title": benchmark.get("jd_title", ""),
            "outcome": benchmark.get("outcome", ""),
            "reason": benchmark.get("reason", ""),
            "decision_notes": benchmark.get("decision_notes", ""),
            "most_recent_title": data.get("most_recent_title", ""),
            "total_years_experience": data.get("total_years_experience"),
            "seniority_level": data.get("seniority_level", ""),
            "skills": [s.get("name", "") for s in data.get("skills", [])],
            "work_summary": _summarize_work(data),
            "education": _summarize_education(data),
            "industry_domains": data.get("industry_domains", []),
            "similarity": benchmark.get("similarity", 0),
        })
    return payload


def _build_fallback_ranking(candidates: list[dict], gate_map: dict[str, dict]) -> list[dict]:
    result = []
    scores = [float(c.get("score", 0)) for c in candidates]
    max_score = max(scores) if scores else 0.0
    for i, c in enumerate(candidates):
        rid = c["resume_id"]
        gate = gate_map.get(rid, {})
        raw_score = _fallback_score_for_rank(i, len(candidates), float(c.get("score", 0)), max_score)
        score = apply_gate_to_score(raw_score, gate)
        must_have_pass = bool(gate.get("must_have_pass", True))
        decision = decision_from_score(score, must_have_pass)

        retrieval_score = float(c.get("score", 0))
        score_ratio = retrieval_score / max_score if max_score > 0 else 0
        confidence = round(0.15 + score_ratio * 0.35, 2)

        result.append({
            "rank": i + 1,
            "resume_id": rid,
            "overall_score": score,
            "decision": decision,
            "decision_confidence": confidence,
            "must_have_pass": must_have_pass,
            "summary": "AI ranking unavailable — results based on keyword and embedding similarity only. Manual review recommended.",
            "matched_skills": gate.get("fallback_matched_skills", []),
            "missing_skills": gate.get("fallback_missing_skills", []),
            "deal_breakers": gate.get("failed_requirements", []),
            "strengths": gate.get("fallback_strengths", []),
            "gaps": gate.get("fallback_gaps", gate.get("failed_requirements", [])),
            "similar_hired_patterns": [],
            "similar_rejected_patterns": [],
            "risk_flags": ["LLM ranking unavailable"],
            "benchmark_comparison": "",
        })
    return result


def _fallback_score_for_rank(index: int, total: int, retrieval_score: float, max_score: float) -> float:
    """Map retrieval quality to a score when LLM ranking is unavailable.

    Uses the retrieval score relative to the best retrieval score to produce
    a 45-78 range, reflecting the lower confidence of non-LLM evaluation.
    """
    if total <= 1:
        return 72.0
    if max_score <= 0:
        return 50.0
    normalized = retrieval_score / max_score
    return round(45.0 + normalized * 33.0, 1)


def _infer_fallback_skill_analysis(
    jd_structured: dict,
    jd_text: str,
    parsed_resume: dict,
    candidate_text: str,
) -> dict[str, list]:
    jd_parts = [jd_text or ""]
    for key in ("required_skills", "preferred_skills"):
        jd_parts.extend(
            item.get("skill", "")
            for item in jd_structured.get(key, [])
            if isinstance(item, dict)
        )
    jd_blob = "\n".join(jd_parts)

    resume_parts = [candidate_text or ""]
    resume_parts.extend(
        skill.get("name", "")
        for skill in parsed_resume.get("skills", [])
        if isinstance(skill, dict)
    )
    resume_parts.append(_summarize_work(parsed_resume))
    resume_blob = "\n".join(resume_parts)

    matched = []
    missing = []
    for skill, aliases in FALLBACK_SKILL_ALIASES:
        in_jd = _contains_any_alias(jd_blob, aliases)
        if not in_jd:
            continue
        if _contains_any_alias(resume_blob, aliases):
            matched.append({
                "skill": skill,
                "evidence": f"JD and resume text both mention {skill}",
                "confidence": 0.6,
            })
        else:
            missing.append(skill)
        if len(matched) >= 8 and len(missing) >= 6:
            break
    matched = matched[:8]
    missing = missing[:6]
    strengths = [f"有明确证据支持：{item['skill']}" for item in matched[:5]]
    gaps = [f"未看到明确证据：{skill}" for skill in missing[:5]]
    return {
        "matched_skills": matched,
        "missing_skills": missing,
        "strengths": strengths,
        "gaps": gaps,
    }


def _infer_fallback_matched_skills(
    jd_structured: dict,
    jd_text: str,
    parsed_resume: dict,
    candidate_text: str,
) -> list[dict]:
    return _infer_fallback_skill_analysis(
        jd_structured=jd_structured,
        jd_text=jd_text,
        parsed_resume=parsed_resume,
        candidate_text=candidate_text,
    )["matched_skills"]


def _contains_any_alias(text: str, aliases: list[str]) -> bool:
    normalized = text.lower()
    return any(alias.lower() in normalized for alias in aliases)


async def _run_llm_ranking(
    jd_structured: dict,
    positive_benchmarks: list[dict],
    negative_benchmarks: list[dict],
    candidate_payload: list[dict],
) -> list[dict]:
    top_k = min(len(candidate_payload), settings.llm_rank_top_k)
    attempts: list[list[dict]] = [candidate_payload[:top_k]]
    retry_top_k = min(3, top_k)
    if retry_top_k and retry_top_k < top_k:
        attempts.append(candidate_payload[:retry_top_k])

    last_error: Exception | None = None
    for attempt_index, payload_slice in enumerate(attempts, start=1):
        try:
            llm_result = await asyncio.wait_for(
                deepseek.chat_json(
                    system_prompt=SYSTEM_PROMPT,
                    user_message=USER_MESSAGE_TEMPLATE.format(
                        jd_json=json.dumps(jd_structured, ensure_ascii=False, indent=2),
                        positive_benchmarks_json=json.dumps(
                            _build_benchmark_payload(positive_benchmarks),
                            ensure_ascii=False,
                            indent=2,
                        ),
                        positive_benchmark_count=len(positive_benchmarks),
                        negative_benchmarks_json=json.dumps(
                            _build_benchmark_payload(negative_benchmarks),
                            ensure_ascii=False,
                            indent=2,
                        ),
                        negative_benchmark_count=len(negative_benchmarks),
                        candidates_json=json.dumps(payload_slice, ensure_ascii=False, indent=2),
                    ),
                    model=settings.match_rank_model,
                    max_tokens=settings.match_rank_max_tokens,
                ),
                timeout=settings.match_rank_timeout_seconds,
            )
            return _extract_ranked_candidates(llm_result)
        except asyncio.TimeoutError as exc:
            if attempt_index < len(attempts):
                logger.warning(
                    "DeepSeek ranking attempt %s/%s timed out after %.1fs (candidates=%d); retrying",
                    attempt_index,
                    len(attempts),
                    settings.match_rank_timeout_seconds,
                    len(payload_slice),
                )
                last_error = exc
                continue
            raise
        except Exception as exc:
            last_error = exc
            if attempt_index == len(attempts):
                break
            logger.warning(
                "DeepSeek ranking attempt %s/%s failed (candidates=%d error=%s type=%s); retrying",
                attempt_index,
                len(attempts),
                len(payload_slice),
                exc,
                type(exc).__name__,
            )

    if last_error is not None:
        raise last_error
    return []


def _extract_ranked_candidates(llm_result: Any) -> list[dict]:
    if isinstance(llm_result, list):
        return [item for item in llm_result if isinstance(item, dict)]
    if isinstance(llm_result, dict):
        ranked = llm_result.get("ranked_candidates", [])
        if isinstance(ranked, list):
            return [item for item in ranked if isinstance(item, dict)]
    raise ValueError("DeepSeek ranking response has unexpected shape")


def _validate_and_repair_ranking(
    ranked: list[dict], candidates: list[dict], gate_map: dict[str, dict]
) -> list[dict]:
    valid_ids = {c["resume_id"] for c in candidates}
    candidate_score = {c["resume_id"]: float(c.get("score", 0)) for c in candidates}
    seen: set[str] = set()
    llm_ranked: list[dict] = []
    omitted: list[dict] = []

    for item in ranked:
        rid = str(item.get("resume_id", ""))
        if not rid or rid not in valid_ids or rid in seen:
            continue
        seen.add(rid)
        llm_ranked.append(
            _normalize_rank_item(item, rid, gate_map.get(rid, {}), candidate_score.get(rid, 0))
        )

    total_candidates = len(candidates)
    max_candidate_score = max(candidate_score.values()) if candidate_score else 0.0
    for index, candidate in enumerate(candidates):
        rid = candidate["resume_id"]
        if rid in seen:
            continue
        gate = gate_map.get(rid, {})
        r_score = float(candidate.get("score", 0))
        fallback = {
            "resume_id": rid,
            "overall_score": _fallback_score_for_rank(index, total_candidates, r_score, max_candidate_score),
            "summary": "AI ranking omitted this candidate — results based on keyword and embedding similarity only.",
            "matched_skills": [],
            "missing_skills": [],
            "deal_breakers": gate.get("failed_requirements", []),
            "strengths": [],
            "gaps": gate.get("failed_requirements", []),
            "similar_hired_patterns": [],
            "similar_rejected_patterns": [],
            "risk_flags": ["LLM omitted this candidate"],
            "benchmark_comparison": "",
        }
        omitted.append(_normalize_rank_item(fallback, rid, gate, float(candidate.get("score", 0))))

    llm_ranked.sort(key=lambda x: x["overall_score"], reverse=True)
    omitted.sort(key=lambda x: x["overall_score"], reverse=True)
    cleaned = llm_ranked + omitted
    for i, item in enumerate(cleaned):
        item["rank"] = i + 1
    return cleaned


def _normalize_rank_item(item: dict, rid: str, gate: dict, retrieval_score: float) -> dict:
    score = apply_gate_to_score(item.get("overall_score", retrieval_score * 100), gate)
    must_have_pass = bool(gate.get("must_have_pass", item.get("must_have_pass", True)))
    decision = item.get("decision") or decision_from_score(score, must_have_pass)
    if decision not in {"qualified", "borderline", "not_qualified"}:
        decision = decision_from_score(score, must_have_pass)
    if not must_have_pass and decision == "qualified":
        decision = decision_from_score(score, must_have_pass)

    confidence = max(0.0, min(1.0, float(item.get("decision_confidence", 0.0))))
    deal_breakers = list(item.get("deal_breakers") or [])
    for failed in gate.get("failed_requirements", []):
        if failed not in deal_breakers:
            deal_breakers.append(failed)

    return {
        "rank": int(item.get("rank", 0) or 0),
        "resume_id": rid,
        "overall_score": score,
        "decision": decision,
        "decision_confidence": confidence,
        "must_have_pass": must_have_pass,
        "summary": item.get("summary", ""),
        "matched_skills": item.get("matched_skills") or [],
        "missing_skills": item.get("missing_skills") or [],
        "deal_breakers": deal_breakers,
        "strengths": item.get("strengths") or [],
        "gaps": item.get("gaps") or [],
        "similar_hired_patterns": item.get("similar_hired_patterns") or [],
        "similar_rejected_patterns": item.get("similar_rejected_patterns") or [],
        "risk_flags": item.get("risk_flags") or [],
        "benchmark_comparison": item.get("benchmark_comparison", ""),
    }


def _to_match_response(
    match_result: MatchResult,
    jd_title: str,
    benchmark_titles: list[str],
    positive_count: int | None = None,
    negative_count: int | None = None,
    candidate_names: dict[str, str] | None = None,
) -> MatchResponse:
    candidate_names = candidate_names or {}
    ranked = [
        CandidateMatchInfo(
            **{
                **item,
                "candidate_name": candidate_names.get(
                    str(item.get("resume_id")), item.get("candidate_name", "")
                ),
            }
        )
        for item in (match_result.ranked_results or [])
    ]
    benchmark_count = len(match_result.benchmark_resume_ids or [])
    return MatchResponse(
        match_id=match_result.id,
        jd_id=match_result.jd_id,
        jd_title=jd_title,
        benchmark_jds=benchmark_titles,
        benchmark_count=benchmark_count,
        positive_benchmark_count=positive_count or 0,
        negative_benchmark_count=negative_count or 0,
        ranked_candidates=ranked,
        created_at=match_result.created_at,
    )


def _build_jd_query_text(structured: dict, raw_text: str) -> str:
    parts = []
    if structured:
        if structured.get("title"):
            parts.append(structured["title"])
        req_skills = [s.get("skill", "") for s in structured.get("required_skills", [])]
        if req_skills:
            parts.append("Required skills: " + ", ".join(req_skills))
        pref_skills = [s.get("skill", "") for s in structured.get("preferred_skills", [])]
        if pref_skills:
            parts.append("Preferred skills: " + ", ".join(pref_skills))
        responsibilities = structured.get("responsibilities_summary", [])
        if responsibilities:
            parts.append("Responsibilities: " + "; ".join(responsibilities[:5]))
        if structured.get("industry_domain"):
            parts.append(f"Industry: {structured['industry_domain']}")
        education = structured.get("education_required", [])
        if education:
            edu_parts = []
            for item in education[:3]:
                if isinstance(item, dict):
                    edu_parts.append(f"{item.get('degree', '')} {item.get('field', '')}".strip())
                else:
                    edu_parts.append(str(item))
            parts.append("Education: " + ", ".join([p for p in edu_parts if p]))
        languages = structured.get("language_requirements", [])
        if languages:
            parts.append("Languages: " + ", ".join(languages))
    return "\n".join(parts) if parts else raw_text[:3000]


async def _load_candidate_names(session: AsyncSession, resume_ids: list[str]) -> dict[str, str]:
    if not resume_ids:
        return {}

    result = await session.execute(
        select(Resume.id, Resume.original_filename, ResumePII.encrypted_name)
        .outerjoin(ResumePII, ResumePII.resume_id == Resume.id)
        .where(
            Resume.id.in_(resume_ids)
        )
    )
    names: dict[str, str] = {}
    for resume_id, original_filename, encrypted_name in result.fetchall():
        name = ""
        try:
            name = pii_service.decrypt(encrypted_name)
        except Exception:
            logger.warning("Failed to decrypt candidate name for resume %s", resume_id)
        if name and pii_service.is_plausible_name(name):
            names[str(resume_id)] = name
            continue

        fallback_name = _candidate_display_name_from_filename(original_filename)
        if fallback_name:
            names[str(resume_id)] = fallback_name
    return names


def _candidate_display_name_from_filename(filename: str | None) -> str:
    if not filename:
        return ""
    name = Path(filename).stem.strip()
    return name if name and name.lower() not in {"unknown", "resume", "cv"} else ""


def _summarize_work(parsed: dict) -> str:
    experiences = parsed.get("work_experiences", [])
    lines = []
    for exp in experiences[:3]:
        lines.append(
            f"{exp.get('title', '')} @ {exp.get('company', '')} "
            f"({exp.get('start_date', '')}-{exp.get('end_date', '')})"
        )
    return " | ".join(lines)


def _summarize_education(parsed: dict) -> str:
    education = parsed.get("education", [])
    lines = []
    for item in education[:2]:
        lines.append(f"{item.get('degree', '')} from {item.get('school', '')}")
    return " | ".join(lines)
