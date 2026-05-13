"""匹配引擎 API -- 核心：双路 RAG + DeepSeek 排序"""

import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.config import settings
from app.middleware.auth import require_auth
from app.models.db import JobDescription, MatchResult, Resume
from app.models.schemas import (CandidateMatchInfo, MatchRequest,
                                 MatchResponse, ParsedJD, ParsedResume)
from app.services.embedding import get_embedding_service
from app.services.search import get_search_service
from app.services.deepseek_client import deepseek
from app.prompts.match_rank import SYSTEM_PROMPT, USER_MESSAGE_TEMPLATE

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("", response_model=MatchResponse)
async def run_match(
    req: MatchRequest,
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    """执行匹配：双路 RAG 检索 + DeepSeek 排序 + 解释生成"""
    # 1. 加载 JD
    result = await session.execute(
        select(JobDescription).where(JobDescription.id == req.jd_id)
    )
    jd = result.scalar_one_or_none()
    if not jd:
        raise HTTPException(404, "JD 不存在")

    jd_structured = jd.structured_data or {}
    emb_svc = get_embedding_service()
    search_svc = get_search_service(emb_svc)

    # 2. 构建 JD 查询向量（使用 requirements chunk 或 full chunk）
    jd_query_text = _build_jd_query_text(jd_structured, jd.raw_text)
    jd_embedding = emb_svc.encode_single(jd_query_text)

    # 3. 双路 RAG 检索（并行执行）
    candidates = await search_svc.search_candidates(session, jd_embedding, jd_query_text)
    benchmarks = await search_svc.search_benchmarks(session, jd_embedding)

    logger.info(f"双路检索完成: {len(candidates)} 候选人, {len(benchmarks)} 标杆")

    # 4. 组装上下文，调用 DeepSeek 排序
    # 4a. 取候选人的结构化数据
    candidate_ids = [UUID(c["resume_id"]) for c in candidates]
    resume_map = {}
    if candidate_ids:
        resume_result = await session.execute(
            select(Resume).where(Resume.id.in_(candidate_ids))
        )
        for r in resume_result.scalars():
            resume_map[str(r.id)] = r

    # 4b. 构建 DeepSeek 输入（仅发送前 llm_rank_top_k 名）
    candidates_for_llm = candidates[: min(len(candidates), settings.llm_rank_top_k)]
    candidates_json = []
    for c in candidates_for_llm:
        rid = c["resume_id"]
        r = resume_map.get(rid)
        if r and r.structured_data:
            parsed = r.structured_data
        else:
            parsed = {}
        candidates_json.append({
            "resume_id": rid,
            "most_recent_title": parsed.get("most_recent_title", ""),
            "total_years_experience": parsed.get("total_years_experience"),
            "seniority_level": parsed.get("seniority_level", ""),
            "skills": [s.get("name", "") for s in parsed.get("skills", [])],
            "work_summary": _summarize_work(parsed),
            "education": _summarize_education(parsed),
            "certifications": parsed.get("certifications", []),
            "languages": parsed.get("languages", []),
            "industry_domains": parsed.get("industry_domains", []),
            "location": parsed.get("location", ""),
            "retrieval_score": round(c["score"], 3),
        })

    benchmarks_json = []
    for b in benchmarks:
        bdata = b.get("structured_data") or {}
        benchmarks_json.append({
            "jd_title": b.get("jd_title", ""),
            "most_recent_title": bdata.get("most_recent_title", ""),
            "total_years_experience": bdata.get("total_years_experience"),
            "seniority_level": bdata.get("seniority_level", ""),
            "skills": [s.get("name", "") for s in bdata.get("skills", [])],
            "work_summary": _summarize_work(bdata),
            "education": _summarize_education(bdata),
            "industry_domains": bdata.get("industry_domains", []),
        })

    # 5. 调用 DeepSeek 排序
    benchmark_jd_titles = [b.get("jd_title", "") for b in benchmarks]

    try:
        result = await deepseek.chat_json(
            system_prompt=SYSTEM_PROMPT,
            user_message=USER_MESSAGE_TEMPLATE.format(
                jd_json=json.dumps(jd_structured, ensure_ascii=False, indent=2),
                benchmarks_json=json.dumps(benchmarks_json, ensure_ascii=False, indent=2),
                benchmark_count=len(benchmarks_json),
                candidates_json=json.dumps(candidates_json, ensure_ascii=False, indent=2),
            ),
            max_tokens=8192,
        )
        ranked = result.get("ranked_candidates", [])
    except Exception as e:
        logger.error(f"DeepSeek 排序失败: {e}")
        ranked = _build_fallback_ranking(candidates)

    # 5b. 校验并修复 LLM 排名输出（补全 LLM 遗漏的候选人）
    ranked = _validate_and_repair_ranking(ranked, candidates)

    # 6. 存储匹配结果
    match_result = MatchResult(
        jd_id=req.jd_id,
        benchmark_jd_ids=[b.get("jd_id") for b in benchmarks],
        benchmark_resume_ids=[b.get("resume_id") for b in benchmarks],
        ranked_results=ranked,
    )
    session.add(match_result)
    await session.commit()

    # 7. 构建响应
    return MatchResponse(
        match_id=match_result.id,
        jd_id=jd.id,
        jd_title=jd.title,
        benchmark_jds=benchmark_jd_titles,
        benchmark_count=len(benchmarks),
        ranked_candidates=[
            CandidateMatchInfo(
                rank=c.get("rank", i + 1),
                resume_id=UUID(c["resume_id"]),
                overall_score=c.get("overall_score", 0),
                summary=c.get("summary", ""),
                matched_skills=c.get("matched_skills", []),
                missing_skills=c.get("missing_skills", []),
                strengths=c.get("strengths", []),
                gaps=c.get("gaps", []),
                benchmark_comparison=c.get("benchmark_comparison", ""),
            )
            for i, c in enumerate(ranked)
        ],
        created_at=match_result.created_at,
    )


@router.get("", response_model=list[MatchResponse])
async def list_matches(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """列出历史匹配记录（分页）"""
    offset = (page - 1) * page_size
    result = await session.execute(
        select(MatchResult)
        .order_by(MatchResult.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    match_results = result.scalars().all()

    # Batch-load all referenced JDs in one query
    jd_ids = {mr.jd_id for mr in match_results}
    all_benchmark_ids = set()
    for mr in match_results:
        if mr.benchmark_jd_ids:
            all_benchmark_ids.update(mr.benchmark_jd_ids)
    jd_ids.update(all_benchmark_ids)

    jd_map: dict = {}
    if jd_ids:
        jd_result = await session.execute(
            select(JobDescription.id, JobDescription.title).where(JobDescription.id.in_(list(jd_ids)))
        )
        jd_map = {str(row[0]): row[1] for row in jd_result.fetchall()}

    responses = []
    for mr in match_results:
        benchmark_jds = []
        if mr.benchmark_jd_ids:
            for bjd_id in mr.benchmark_jd_ids:
                title = jd_map.get(str(bjd_id))
                if title:
                    benchmark_jds.append(title)

        responses.append(MatchResponse(
            match_id=mr.id,
            jd_id=mr.jd_id,
            jd_title=jd_map.get(str(mr.jd_id), ""),
            benchmark_jds=benchmark_jds,
            benchmark_count=len(mr.benchmark_resume_ids or []),
            ranked_candidates=[
                CandidateMatchInfo(**c) for c in (mr.ranked_results or [])
            ],
            created_at=mr.created_at,
        ))

    return responses


@router.get("/{match_id}", response_model=MatchResponse)
async def get_match_result(
    match_id: UUID,
    session: AsyncSession = Depends(get_session),
):
    """获取历史匹配结果"""
    result = await session.execute(
        select(MatchResult).where(MatchResult.id == match_id)
    )
    mr = result.scalar_one_or_none()
    if not mr:
        raise HTTPException(404, "匹配结果不存在")

    jd = await session.execute(select(JobDescription).where(JobDescription.id == mr.jd_id))
    jd = jd.scalar_one_or_none()

    # Resolve benchmark JD IDs to titles (consistent with list endpoint)
    benchmark_jds = []
    if mr.benchmark_jd_ids:
        bjd_result = await session.execute(
            select(JobDescription.title).where(JobDescription.id.in_(mr.benchmark_jd_ids))
        )
        benchmark_jds = [row[0] for row in bjd_result.fetchall()]

    return MatchResponse(
        match_id=mr.id,
        jd_id=mr.jd_id,
        jd_title=jd.title if jd else "",
        benchmark_jds=benchmark_jds,
        benchmark_count=len(mr.benchmark_resume_ids or []),
        ranked_candidates=[
            CandidateMatchInfo(**c) for c in (mr.ranked_results or [])
        ],
        created_at=mr.created_at,
    )


def _build_fallback_ranking(candidates: list[dict]) -> list[dict]:
    return [
        {
            "rank": i + 1,
            "resume_id": c["resume_id"],
            "overall_score": min(round(float(c.get("score", 0)) * 100), 100),
            "summary": f"检索匹配度: {c.get('score', 0):.3f}（DeepSeek 排序服务暂时不可用）",
            "matched_skills": [],
            "missing_skills": [],
            "strengths": [],
            "gaps": [],
            "benchmark_comparison": "",
        }
        for i, c in enumerate(candidates[:50])
    ]


def _validate_and_repair_ranking(
    ranked: list[dict], candidates: list[dict]
) -> list[dict]:
    valid_ids = {c["resume_id"] for c in candidates}
    seen: set[str] = set()
    cleaned: list[dict] = []

    for item in ranked:
        rid = str(item.get("resume_id", ""))
        if not rid or rid not in valid_ids:
            logger.warning(f"丢弃未知/无效的 resume_id: {rid}")
            continue
        if rid in seen:
            logger.warning(f"丢弃重复的 resume_id: {rid}")
            continue
        seen.add(rid)
        score = float(item.get("overall_score", 0))
        item["overall_score"] = max(0.0, min(100.0, score))
        item.setdefault("matched_skills", [])
        item.setdefault("missing_skills", [])
        item.setdefault("strengths", [])
        item.setdefault("gaps", [])
        item.setdefault("benchmark_comparison", "")
        cleaned.append(item)

    # 追加 LLM 遗漏的候选人（使用检索分数作为 fallback）
    for c in candidates:
        rid = c["resume_id"]
        if rid not in seen:
            cleaned.append({
                "rank": 0,
                "resume_id": rid,
                "overall_score": min(round(float(c.get("score", 0)) * 100), 100),
                "summary": f"检索匹配度: {c.get('score', 0):.3f}（LLM 未返回该候选人）",
                "matched_skills": [],
                "missing_skills": [],
                "strengths": [],
                "gaps": [],
                "benchmark_comparison": "",
            })
            seen.add(rid)

    # 按分数降序排列，重新编号
    cleaned.sort(key=lambda x: x["overall_score"], reverse=True)
    for i, item in enumerate(cleaned):
        item["rank"] = i + 1

    return cleaned


def _build_jd_query_text(structured: dict, raw_text: str) -> str:
    """构建用于向量检索的 JD 查询文本（包含技能、职责、领域、学历等）"""
    parts = []
    if structured:
        title = structured.get("title", "")
        if title:
            parts.append(title)

        req_skills = [s.get("skill", "") for s in structured.get("required_skills", [])]
        if req_skills:
            parts.append("必备技能：" + "、".join(req_skills))
        pref_skills = [s.get("skill", "") for s in structured.get("preferred_skills", [])]
        if pref_skills:
            parts.append("加分技能：" + "、".join(pref_skills))

        responsibilities = structured.get("responsibilities_summary", [])
        if responsibilities:
            parts.append("工作职责：" + "；".join(responsibilities[:5]))

        industry = structured.get("industry_domain", "")
        if industry:
            parts.append(f"所属行业：{industry}")

        education = structured.get("education_required", [])
        if education:
            edu_parts = []
            for e in education[:3]:
                if isinstance(e, dict):
                    deg = e.get("degree", "")
                    fld = e.get("field", "")
                    edu_parts.append(f"{deg} {fld}".strip() or str(e))
                else:
                    edu_parts.append(str(e))
            if edu_parts:
                parts.append("学历要求：" + "、".join(edu_parts))

        languages = structured.get("language_requirements", [])
        if languages:
            parts.append("语言要求：" + "、".join(languages))

    if not parts:
        parts.append(raw_text[:3000])

    return "\n".join(parts)


def _summarize_work(parsed: dict) -> str:
    """提取工作经历摘要"""
    exps = parsed.get("work_experiences", [])
    if not exps:
        return ""
    lines = []
    for exp in exps[:3]:  # 最多取最近 3 段
        lines.append(f"{exp.get('title', '')} @ {exp.get('company', '')} ({exp.get('start_date', '')}-{exp.get('end_date', '')})")
    return " | ".join(lines)


def _summarize_education(parsed: dict) -> str:
    """提取教育背景摘要"""
    edu = parsed.get("education", [])
    if not edu:
        return ""
    lines = []
    for e in edu[:2]:
        lines.append(f"{e.get('degree', '')} from {e.get('school', '')}")
    return " | ".join(lines)
