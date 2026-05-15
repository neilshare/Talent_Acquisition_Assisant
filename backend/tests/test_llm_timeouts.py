import asyncio
import os
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_llm_timeouts.db"

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal, init_db
from app.api.routes.jds import create_jd
from app.api.routes.matches import run_match
from app.models.db import JobDescription, Resume
from app.models.schemas import JDCreateRequest, MatchRequest


class _FakeEmbeddingService:
    def encode(self, texts, show_progress=False):
        return [[0.0] * settings.embedding_dim for _ in texts]

    def encode_single(self, text):
        return [0.0] * settings.embedding_dim


class _FakeSearchService:
    def __init__(self, resume_id="resume-1"):
        self.resume_id = resume_id

    async def search_candidates(self, session, jd_embedding, jd_text="", top_k=None):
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
                        response = await create_jd(req=req, session=session, _=True)
            elapsed = time.perf_counter() - start

        self.assertLess(elapsed, 0.1)
        self.assertEqual(response.title, "SmokeTest-JD")

    async def test_match_returns_fallback_quickly_when_llm_stalls(self):
        async def slow_chat_json(*args, **kwargs):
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
            await session.commit()

        async with AsyncSessionLocal() as session:
            jd = (await session.execute(select(JobDescription).where(JobDescription.id == jd_id))).scalar_one()
            self.assertEqual(jd.title, "Backend Engineer")

            start = time.perf_counter()
            with patch("app.api.routes.matches.deepseek.chat_json", side_effect=slow_chat_json):
                with patch("app.api.routes.matches.get_embedding_service", return_value=_FakeEmbeddingService()):
                    with patch("app.api.routes.matches.get_search_service", return_value=_FakeSearchService(resume_id)):
                        with patch.object(settings, "match_rank_timeout_seconds", 0.01, create=True):
                            response = await run_match(
                                req=MatchRequest(jd_id=jd_id),
                                session=session,
                                _=True,
                            )
            elapsed = time.perf_counter() - start

        self.assertLess(elapsed, 0.1)
        self.assertEqual(len(response.ranked_candidates), 1)
        self.assertIn("LLM ranking unavailable", response.ranked_candidates[0].summary)
