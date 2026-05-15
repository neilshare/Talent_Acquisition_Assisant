import os
import unittest
import uuid
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_historical_outcomes.db"

from fastapi import HTTPException

from app.api.routes.historical import create_historical_hire
from app.database import AsyncSessionLocal, init_db
from app.models.db import CandidateOutcome, JobDescription, Resume
from app.models.schemas import HistoricalHireCreate


class HistoricalOutcomeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_historical_outcomes.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()

    async def asyncTearDown(self):
        db_path = Path("data/test_historical_outcomes.db")
        if db_path.exists():
            db_path.unlink()

    async def test_existing_candidate_outcome_reports_clear_conflict(self):
        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        resume_id = f"resume-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(JobDescription(id=jd_id, title="Backend", raw_text="Python"))
            session.add(
                Resume(
                    id=resume_id,
                    source_hash=resume_id,
                    original_filename="r.txt",
                    raw_text="Python",
                )
            )
            session.add(CandidateOutcome(jd_id=jd_id, resume_id=resume_id, outcome="hired"))
            await session.commit()

        async with AsyncSessionLocal() as session:
            with self.assertRaises(HTTPException) as ctx:
                await create_historical_hire(
                    HistoricalHireCreate(jd_id=jd_id, resume_id=resume_id),
                    session=session,
                    _=True,
                )

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("Outcome", str(ctx.exception.detail))
