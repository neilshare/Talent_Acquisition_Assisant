import asyncio
import os
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi import BackgroundTasks

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_llm_timeouts.db"

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.api.routes.jds import create_jd
from app.api.routes.jds import _process_jd_ingest
from app.api.routes.matches import _build_candidate_payload, run_match
from app.api.routes.resumes import _process_resume_ingest
from app.models.db import JDChunk, JobDescription, Resume, ResumeChunk, ResumePII
from app.models.schemas import JDCreateRequest, MatchRequest
from app.services.pii import pii_service


class _FakeEmbeddingService:
    def encode(self, texts, show_progress=False):
        return [[0.0] * settings.embedding_dim for _ in texts]

    def encode_single(self, text):
        return [0.0] * settings.embedding_dim


class _FakeSearchService:
    def __init__(self, resume_id="resume-1"):
        self.resume_id = resume_id

    async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None, resume_statuses=None):
        return [
            {
                "resume_id": self.resume_id,
                "chunk_type": "full",
                "chunk_text": "Python FastAPI engineer",
                "score": 0.82,
            }
        ]

    async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
        return []


class LLMTimeoutFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_llm_timeouts.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()

    async def asyncTearDown(self):
        db_path = Path("data/test_llm_timeouts.db")
        if db_path.exists():
            db_path.unlink()

    async def test_create_jd_returns_quickly_when_llm_stalls(self):
        async def slow_chat_json(*args, **kwargs):
            await asyncio.sleep(0.2)
            return {"title": "slow"}

        req = JDCreateRequest(
            title="SmokeTest-JD",
            raw_text="Python and FastAPI",
            department="Engineering",
            location="Beijing",
        )

        async with AsyncSessionLocal() as session:
            start = time.perf_counter()
            with patch("app.api.routes.jds.deepseek.chat_json", side_effect=slow_chat_json):
                    with patch("app.api.routes.jds.get_embedding_service", return_value=_FakeEmbeddingService()):
                        with patch.object(settings, "jd_extract_timeout_seconds", 0.01, create=True):
                            response = await create_jd(
                                req=req,
                                session=session,
                                background_tasks=BackgroundTasks(),
                                _=True,
                            )
            elapsed = time.perf_counter() - start

        self.assertLess(elapsed, 0.7)
        self.assertEqual(response.title, "SmokeTest-JD")

    async def test_match_returns_fallback_quickly_when_llm_stalls(self):
        captured_models: list[str | None] = []
        captured_max_tokens: list[int | None] = []

        async def slow_chat_json(*args, **kwargs):
            captured_models.append(kwargs.get("model"))
            captured_max_tokens.append(kwargs.get("max_tokens"))
            await asyncio.sleep(0.2)
            return {"ranked_candidates": []}

        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        resume_id = f"resume-{suffix}"
        async with AsyncSessionLocal() as session:
            jd = JobDescription(
                id=jd_id,
                title="Backend Engineer",
                raw_text="Python and FastAPI",
                structured_data={"title": "Backend Engineer", "required_skills": []},
            )
            resume = Resume(
                id=resume_id,
                source_hash=resume_id,
                original_filename="candidate.txt",
                raw_text="Python FastAPI engineer",
                structured_data={
                    "most_recent_title": "Backend Engineer",
                    "skills": [{"name": "Python"}],
                    "work_experiences": [],
                    "education": [],
                },
            )
            session.add(jd)
            session.add(resume)
            session.add(
                ResumePII(
                    resume_id=resume_id,
                    encrypted_name=pii_service.encrypt("Alice Chen"),
                )
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            jd = (await session.execute(select(JobDescription).where(JobDescription.id == jd_id))).scalar_one()
            self.assertEqual(jd.title, "Backend Engineer")

            start = time.perf_counter()
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=slow_chat_json):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_FakeSearchService(resume_id)):
                        with patch.object(settings, "match_rank_timeout_seconds", 0.01, create=True):
                            with patch.object(settings, "match_rank_max_tokens", 8192, create=True):
                                response = await run_match(
                                    req=MatchRequest(jd_id=jd_id),
                                    session=session,
                                    _=True,
                                )
            elapsed = time.perf_counter() - start

        self.assertLess(elapsed, 0.2)
        self.assertEqual(len(response.ranked_candidates), 1)
        self.assertEqual(response.ranked_candidates[0].candidate_name, "Alice Chen")
        self.assertIn("AI ranking unavailable", response.ranked_candidates[0].summary)
        self.assertEqual(captured_models, ["deepseek-v4-flash"])
        self.assertEqual(captured_max_tokens, [8192])

    async def test_match_uses_filename_when_stored_name_is_resume_heading(self):
        async def slow_chat_json(*args, **kwargs):
            await asyncio.sleep(0.2)
            return {"ranked_candidates": []}

        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        resume_id = f"resume-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="ADAS Engineer",
                    raw_text="ADAS planning and control",
                    structured_data={"title": "ADAS Engineer", "required_skills": []},
                )
            )
            session.add(
                Resume(
                    id=resume_id,
                    source_hash=resume_id,
                    original_filename="candidate_07.txt",
                    raw_text="个人概述\nADAS planning and control engineer",
                    structured_data={
                        "most_recent_title": "ADAS Engineer",
                        "skills": [{"name": "ADAS"}],
                        "work_experiences": [],
                        "education": [],
                    },
                )
            )
            session.add(
                ResumePII(
                    resume_id=resume_id,
                    encrypted_name=pii_service.encrypt("个人概述"),
                )
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=slow_chat_json):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_FakeSearchService(resume_id)):
                        with patch.object(settings, "match_rank_timeout_seconds", 0.01, create=True):
                            response = await run_match(
                                req=MatchRequest(jd_id=jd_id),
                                session=session,
                                _=True,
                            )

        self.assertEqual(response.ranked_candidates[0].candidate_name, "candidate_07")

    async def test_match_keeps_all_candidates_when_only_top_k_are_sent_to_llm(self):
        suffix = uuid.uuid4().hex
        resume_ids = [f"resume-{name}-{suffix}" for name in ("a", "b", "c")]

        async def partial_chat_json(*args, **kwargs):
            return {
                "ranked_candidates": [
                    {
                        "rank": 1,
                        "resume_id": resume_ids[0],
                        "overall_score": 88,
                        "decision": "qualified",
                        "decision_confidence": 0.8,
                        "must_have_pass": True,
                        "summary": "Top candidate from LLM subset.",
                        "matched_skills": [],
                        "missing_skills": [],
                        "deal_breakers": [],
                        "strengths": [],
                        "gaps": [],
                        "similar_hired_patterns": [],
                        "similar_rejected_patterns": [],
                        "risk_flags": [],
                        "benchmark_comparison": "",
                    }
                ]
            }

        class _ThreeCandidateSearchService:
            async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None, resume_statuses=None):
                return [
                    {"resume_id": resume_ids[0], "chunk_type": "full", "chunk_text": "ADAS", "score": 0.82},
                    {"resume_id": resume_ids[1], "chunk_type": "full", "chunk_text": "MPC", "score": 0.79},
                    {"resume_id": resume_ids[2], "chunk_type": "full", "chunk_text": "ROS", "score": 0.76},
                ]

            async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
                return []

        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="ADAS Engineer",
                    raw_text="ADAS and planning",
                    structured_data={"title": "ADAS Engineer", "required_skills": []},
                )
            )
            for resume_id in resume_ids:
                session.add(
                    Resume(
                        id=resume_id,
                        source_hash=resume_id,
                        original_filename=f"{resume_id}.txt",
                        raw_text="ADAS engineer",
                        structured_data={"skills": [], "work_experiences": [], "education": []},
                    )
                )
            await session.commit()

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=partial_chat_json):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_ThreeCandidateSearchService()):
                        with patch.object(settings, "llm_rank_top_k", 1, create=True):
                            response = await run_match(
                                req=MatchRequest(jd_id=jd_id),
                                session=session,
                                _=True,
                            )

        self.assertEqual(len(response.ranked_candidates), 3)
        self.assertEqual(response.ranked_candidates[0].resume_id, resume_ids[0])

    async def test_match_keeps_llm_ranked_candidates_ahead_of_omitted_candidates(self):
        suffix = uuid.uuid4().hex
        resume_ids = [f"resume-{name}-{suffix}" for name in ("a", "b", "c")]

        async def low_score_llm(*args, **kwargs):
            return {
                "ranked_candidates": [
                    {
                        "rank": 1,
                        "resume_id": resume_ids[0],
                        "overall_score": 60,
                        "decision": "borderline",
                        "decision_confidence": 0.7,
                        "must_have_pass": True,
                        "summary": "LLM ranked candidate.",
                        "matched_skills": [],
                        "missing_skills": [],
                        "deal_breakers": [],
                        "strengths": [],
                        "gaps": [],
                        "similar_hired_patterns": [],
                        "similar_rejected_patterns": [],
                        "risk_flags": [],
                        "benchmark_comparison": "",
                    }
                ]
            }

        class _ThreeCandidateSearchService:
            async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None, resume_statuses=None):
                return [
                    {"resume_id": resume_ids[0], "chunk_type": "full", "chunk_text": "ADAS", "score": 0.82},
                    {"resume_id": resume_ids[1], "chunk_type": "full", "chunk_text": "MPC", "score": 0.79},
                    {"resume_id": resume_ids[2], "chunk_type": "full", "chunk_text": "ROS", "score": 0.76},
                ]

            async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
                return []

        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="ADAS Engineer",
                    raw_text="ADAS and planning",
                    structured_data={"title": "ADAS Engineer", "required_skills": []},
                )
            )
            for resume_id in resume_ids:
                session.add(
                    Resume(
                        id=resume_id,
                        source_hash=resume_id,
                        original_filename=f"{resume_id}.txt",
                        raw_text="ADAS engineer",
                        structured_data={"skills": [], "work_experiences": [], "education": []},
                    )
                )
            await session.commit()

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=low_score_llm):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_ThreeCandidateSearchService()):
                        with patch.object(settings, "llm_rank_top_k", 1, create=True):
                            response = await run_match(
                                req=MatchRequest(jd_id=jd_id),
                                session=session,
                                _=True,
                            )

        self.assertEqual(response.ranked_candidates[0].resume_id, resume_ids[0])
        self.assertEqual(response.ranked_candidates[0].summary, "LLM ranked candidate.")
        self.assertIn("LLM omitted this candidate", response.ranked_candidates[1].risk_flags)

    async def test_match_accepts_list_result_from_llm(self):
        suffix = uuid.uuid4().hex
        resume_id = f"resume-a-{suffix}"

        async def list_chat_json(*args, **kwargs):
            return [
                {
                    "rank": 1,
                    "resume_id": resume_id,
                    "overall_score": 88,
                    "decision": "qualified",
                    "decision_confidence": 0.8,
                    "must_have_pass": True,
                    "summary": "List-style LLM response.",
                    "matched_skills": [],
                    "missing_skills": [],
                    "deal_breakers": [],
                    "strengths": [],
                    "gaps": [],
                    "similar_hired_patterns": [],
                    "similar_rejected_patterns": [],
                    "risk_flags": [],
                    "benchmark_comparison": "",
                }
            ]

        class _SingleCandidateSearchService:
            async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None, resume_statuses=None):
                return [
                    {"resume_id": resume_id, "chunk_type": "full", "chunk_text": "ADAS", "score": 0.82},
                ]

            async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
                return []

        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="ADAS Engineer",
                    raw_text="ADAS and planning",
                    structured_data={"title": "ADAS Engineer", "required_skills": []},
                )
            )
            session.add(
                Resume(
                    id=resume_id,
                    source_hash=resume_id,
                    original_filename=f"{resume_id}.txt",
                    raw_text="ADAS engineer",
                    structured_data={"skills": [], "work_experiences": [], "education": []},
                )
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=list_chat_json):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_SingleCandidateSearchService()):
                        response = await run_match(
                            req=MatchRequest(jd_id=jd_id),
                            session=session,
                            _=True,
                        )

        self.assertEqual(response.ranked_candidates[0].resume_id, resume_id)
        self.assertEqual(response.ranked_candidates[0].summary, "List-style LLM response.")

    async def test_match_retries_with_smaller_llm_payload_after_parse_failure(self):
        call_candidate_counts: list[int] = []
        suffix = uuid.uuid4().hex
        resume_ids = [f"resume-{name}-{suffix}" for name in ("a", "b", "c", "d", "e")]

        async def flaky_chat_json(*args, **kwargs):
            user_message = kwargs["user_message"]
            marker = "Candidates:\n"
            start = user_message.index(marker) + len(marker)
            end = user_message.index("\n\nReturn this exact JSON shape:")
            candidate_payload = user_message[start:end]
            call_candidate_counts.append(candidate_payload.count('"resume_id"'))
            if len(call_candidate_counts) == 1:
                raise ValueError("无法从 DeepSeek 响应中解析 JSON")
            return {
                "ranked_candidates": [
                    {
                        "rank": 1,
                        "resume_id": resume_ids[0],
                        "overall_score": 88,
                        "decision": "qualified",
                        "decision_confidence": 0.8,
                        "must_have_pass": True,
                        "summary": "Retry succeeded.",
                        "matched_skills": [],
                        "missing_skills": [],
                        "deal_breakers": [],
                        "strengths": [],
                        "gaps": [],
                        "similar_hired_patterns": [],
                        "similar_rejected_patterns": [],
                        "risk_flags": [],
                        "benchmark_comparison": "",
                    }
                ]
            }

        class _FiveCandidateSearchService:
            async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None, resume_statuses=None):
                return [
                    {"resume_id": resume_ids[0], "chunk_type": "full", "chunk_text": "ADAS", "score": 0.82},
                    {"resume_id": resume_ids[1], "chunk_type": "full", "chunk_text": "MPC", "score": 0.79},
                    {"resume_id": resume_ids[2], "chunk_type": "full", "chunk_text": "ROS", "score": 0.76},
                    {"resume_id": resume_ids[3], "chunk_type": "full", "chunk_text": "PID", "score": 0.73},
                    {"resume_id": resume_ids[4], "chunk_type": "full", "chunk_text": "LQR", "score": 0.70},
                ]

            async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
                return []

        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="ADAS Engineer",
                    raw_text="ADAS and planning",
                    structured_data={"title": "ADAS Engineer", "required_skills": []},
                )
            )
            for resume_id in resume_ids:
                session.add(
                    Resume(
                        id=resume_id,
                        source_hash=resume_id,
                        original_filename=f"{resume_id}.txt",
                        raw_text="ADAS engineer",
                        structured_data={"skills": [], "work_experiences": [], "education": []},
                    )
                )
            await session.commit()

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=flaky_chat_json):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_FiveCandidateSearchService()):
                        response = await run_match(
                            req=MatchRequest(jd_id=jd_id),
                            session=session,
                            _=True,
                        )

        self.assertEqual(call_candidate_counts, [5, 3])
        self.assertEqual(response.ranked_candidates[0].resume_id, resume_ids[0])
        self.assertEqual(response.ranked_candidates[0].summary, "Retry succeeded.")

    async def test_resume_background_processing_updates_chunks(self):
        suffix = uuid.uuid4().hex
        resume_id = f"resume-{suffix}"
        async with AsyncSessionLocal() as session:
            resume = Resume(
                id=resume_id,
                source_hash=resume_id,
                original_filename="candidate.txt",
                raw_text="Python FastAPI engineer",
                structured_data={},
            )
            session.add(resume)
            await session.commit()

        async def fast_chat_json(*args, **kwargs):
            return {
                "summary": "Experienced backend engineer",
                "skills": [{"name": "Python"}, {"name": "FastAPI"}],
                "work_experiences": [],
                "education": [],
                "certifications": [],
                "languages": [],
            }

        with patch("app.api.routes.resumes.deepseek.chat_json", side_effect=fast_chat_json):
            with patch("app.api.routes.resumes.get_embedding_service", return_value=_FakeEmbeddingService()):
                await _process_resume_ingest(resume_id, "Python FastAPI engineer", "Python FastAPI engineer")

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Resume).where(Resume.id == resume_id))
            updated = result.scalar_one()
            self.assertEqual(updated.structured_data["summary"], "Experienced backend engineer")

            chunks = await session.execute(select(ResumeChunk).where(ResumeChunk.resume_id == resume_id))
            self.assertGreaterEqual(len(chunks.scalars().all()), 1)

    async def test_jd_background_processing_updates_chunks(self):
        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            jd = JobDescription(
                id=jd_id,
                title="Backend Engineer",
                raw_text="Python and FastAPI",
                structured_data={},
            )
            session.add(jd)
            await session.commit()

        async def fast_chat_json(*args, **kwargs):
            return {
                "title": "Backend Engineer",
                "required_skills": [{"skill": "Python", "importance": "must_have"}],
                "preferred_skills": [],
                "responsibilities_summary": ["Build APIs"],
            }

        with patch("app.api.routes.jds.deepseek.chat_json", side_effect=fast_chat_json):
            with patch("app.api.routes.jds.get_embedding_service", return_value=_FakeEmbeddingService()):
                await _process_jd_ingest(jd_id, "Python and FastAPI", "Backend Engineer", "Engineering", "Beijing")

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(JobDescription).where(JobDescription.id == jd_id))
            updated = result.scalar_one()
            self.assertEqual(updated.structured_data["title"], "Backend Engineer")

            chunks = await session.execute(select(JDChunk).where(JDChunk.jd_id == jd_id))
            self.assertGreaterEqual(len(chunks.scalars().all()), 1)

    # ── 修复验证测试 ──────────────────────────────────────────────

    def test_fallback_fields_excluded_from_llm_payload(self):
        """gate_map 保留 fallback_* 字段, LLM 载荷不包含它们."""
        candidates = [
            {"resume_id": "res-1", "chunk_type": "full", "chunk_text": "ADAS C++ Python", "score": 0.013},
        ]
        resume_map = {
            "res-1": Resume(
                id="res-1",
                source_hash="h1",
                original_filename="c1.txt",
                raw_text="ADAS C++ Python",
                structured_data={"skills": [], "work_experiences": [], "education": []},
            ),
        }
        jd_structured = {"title": "ADAS Engineer", "required_skills": []}
        payload, gate_map = _build_candidate_payload(candidates, resume_map, jd_structured)

        # LLM 载荷中不应包含 fallback_* 键
        llm_gate = payload[0]["gate_result"]
        for key in llm_gate:
            self.assertFalse(
                key.startswith("fallback_"),
                f"LLM payload must not include fallback key: {key}",
            )
        self.assertIn("must_have_pass", llm_gate)

        # gate_map 中应保留完整的 fallback_* 键供降级路径使用
        gate = gate_map["res-1"]
        self.assertIn("fallback_matched_skills", gate)
        self.assertIn("fallback_missing_skills", gate)

    def test_jd_extract_timeout_config(self):
        """JD 解析超时应为 20s."""
        self.assertEqual(settings.jd_extract_timeout_seconds, 20.0)

    async def test_match_retries_on_timeout(self):
        """首次 LLM 调用超时后应重试更少的候选人数，而非直接降级."""
        call_counts: list[int] = []
        suffix = uuid.uuid4().hex
        resume_ids = [f"resume-{name}-{suffix}" for name in ("a", "b", "c", "d", "e")]

        # 第一次调用超时,第二次成功
        call_index = 0
        async def timeout_then_ok(*args, **kwargs):
            nonlocal call_index
            user_message = kwargs["user_message"]
            marker = "Candidates:\n"
            start = user_message.index(marker) + len(marker)
            end = user_message.index("\n\nReturn this exact JSON shape:")
            candidate_payload = user_message[start:end]
            call_counts.append(candidate_payload.count('"resume_id"'))
            call_index += 1
            if call_index == 1:
                raise asyncio.TimeoutError("simulated timeout")
            return {
                "ranked_candidates": [
                    {
                        "rank": 1,
                        "resume_id": resume_ids[0],
                        "overall_score": 88,
                        "decision": "qualified",
                        "decision_confidence": 0.8,
                        "must_have_pass": True,
                        "summary": "Retry after timeout succeeded.",
                        "matched_skills": [],
                        "missing_skills": [],
                        "deal_breakers": [],
                        "strengths": [],
                        "gaps": [],
                        "similar_hired_patterns": [],
                        "similar_rejected_patterns": [],
                        "risk_flags": [],
                        "benchmark_comparison": "",
                    }
                ]
            }

        class _FiveCandidateSearchService:
            async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None, resume_statuses=None):
                return [
                    {"resume_id": resume_ids[0], "chunk_type": "full", "chunk_text": "ADAS", "score": 0.82},
                    {"resume_id": resume_ids[1], "chunk_type": "full", "chunk_text": "MPC", "score": 0.79},
                    {"resume_id": resume_ids[2], "chunk_type": "full", "chunk_text": "ROS", "score": 0.76},
                    {"resume_id": resume_ids[3], "chunk_type": "full", "chunk_text": "PID", "score": 0.73},
                    {"resume_id": resume_ids[4], "chunk_type": "full", "chunk_text": "LQR", "score": 0.70},
                ]

            async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
                return []

        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="ADAS Engineer",
                    raw_text="ADAS and planning",
                    structured_data={"title": "ADAS Engineer", "required_skills": []},
                )
            )
            for resume_id in resume_ids:
                session.add(
                    Resume(
                        id=resume_id,
                        source_hash=resume_id,
                        original_filename=f"{resume_id}.txt",
                        raw_text="ADAS engineer",
                        structured_data={"skills": [], "work_experiences": [], "education": []},
                    )
                )
            await session.commit()

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=timeout_then_ok):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_FiveCandidateSearchService()):
                        with patch.object(settings, "match_rank_timeout_seconds", 0.01, create=True):
                            with patch.object(settings, "match_rank_max_tokens", 8192, create=True):
                                response = await run_match(
                                    req=MatchRequest(jd_id=jd_id),
                                    session=session,
                                    _=True,
                                )

        # 第一次 5 人超时 → 重试 3 人成功
        self.assertEqual(call_counts, [5, 3])
        self.assertEqual(response.ranked_candidates[0].summary, "Retry after timeout succeeded.")
