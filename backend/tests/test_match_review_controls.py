import os
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_match_review_controls.db"

from app.api.routes.matches import run_match
from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.models.db import JobDescription, Resume
from app.models.schemas import MatchRequest


class _FakeEmbeddingService:
    def encode_single(self, text):
        return [0.0] * settings.embedding_dim


class _CapturingSearchService:
    def __init__(self, candidate_id: str):
        self.candidate_id = candidate_id
        self.search_candidates_kwargs = None

    async def search_candidates(self, *args, **kwargs):
        self.search_candidates_kwargs = kwargs
        return [
            {
                "resume_id": self.candidate_id,
                "chunk_type": "full",
                "chunk_text": "Python FastAPI engineer",
                "score": 0.82,
            }
        ]

    async def search_outcome_benchmarks(self, session, jd_embedding, outcomes):
        return []


class MatchReviewControlsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_match_review_controls.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()

    async def asyncTearDown(self):
        db_path = Path("data/test_match_review_controls.db")
        if db_path.exists():
            db_path.unlink()

    async def test_match_requests_only_pending_review_candidates(self):
        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        resume_id = f"resume-{suffix}"
        search_service = _CapturingSearchService(resume_id)

        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="Backend Engineer",
                    raw_text="Python and FastAPI",
                    structured_data={"title": "Backend Engineer", "required_skills": []},
                )
            )
            session.add(
                Resume(
                    id=resume_id,
                    source_hash=resume_id,
                    original_filename="candidate.txt",
                    raw_text="Python FastAPI engineer",
                    structured_data={"skills": [{"name": "Python"}], "work_experiences": [], "education": []},
                    status="candidate",
                )
            )
            await session.commit()

        async def llm_ok(*args, **kwargs):
            return {
                "ranked_candidates": [
                    {
                        "rank": 1,
                        "resume_id": resume_id,
                        "overall_score": 88,
                        "decision": "qualified",
                        "decision_confidence": 0.8,
                        "must_have_pass": True,
                        "summary": "Pending review only.",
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

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=llm_ok):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=search_service):
                        await run_match(
                            req=MatchRequest(jd_id=jd_id),
                            session=session,
                            _=True,
                        )

        self.assertEqual(search_service.search_candidates_kwargs["resume_statuses"], ["candidate"])

    async def test_manual_positive_and_negative_samples_affect_benchmark_counts(self):
        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        candidate_id = f"candidate-{suffix}"
        hired_id = f"hired-{suffix}"
        rejected_id = f"rejected-{suffix}"
        search_service = _CapturingSearchService(candidate_id)

        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="Backend Engineer",
                    raw_text="Python and FastAPI",
                    structured_data={"title": "Backend Engineer", "required_skills": []},
                )
            )
            session.add_all(
                [
                    Resume(
                        id=candidate_id,
                        source_hash=candidate_id,
                        original_filename="candidate.txt",
                        raw_text="candidate",
                        structured_data={"skills": [{"name": "Python"}], "work_experiences": [], "education": []},
                        status="candidate",
                    ),
                    Resume(
                        id=hired_id,
                        source_hash=hired_id,
                        original_filename="hired.txt",
                        raw_text="hired sample",
                        structured_data={"skills": [{"name": "Python"}], "work_experiences": [], "education": []},
                        status="hired",
                    ),
                    Resume(
                        id=rejected_id,
                        source_hash=rejected_id,
                        original_filename="rejected.txt",
                        raw_text="rejected sample",
                        structured_data={"skills": [{"name": "Python"}], "work_experiences": [], "education": []},
                        status="rejected",
                    ),
                ]
            )
            await session.commit()

        async def llm_ok(*args, **kwargs):
            return {
                "ranked_candidates": [
                    {
                        "rank": 1,
                        "resume_id": candidate_id,
                        "overall_score": 88,
                        "decision": "qualified",
                        "decision_confidence": 0.8,
                        "must_have_pass": True,
                        "summary": "Manual samples included.",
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

        async with AsyncSessionLocal() as session:
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=llm_ok):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=search_service):
                        response = await run_match(
                            req=MatchRequest(
                                jd_id=jd_id,
                                positive_resume_ids=[hired_id],
                                negative_resume_ids=[rejected_id],
                            ),
                            session=session,
                            _=True,
                        )

        self.assertEqual(response.positive_benchmark_count, 1)
        self.assertEqual(response.negative_benchmark_count, 1)
