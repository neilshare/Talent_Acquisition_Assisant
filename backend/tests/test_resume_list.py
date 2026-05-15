import os
import unittest
import uuid
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_resume_list.db"

from app.api.routes.resumes import list_resumes
from app.database import AsyncSessionLocal, init_db
from app.models.db import Resume


class ResumeListTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_resume_list.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()

    async def asyncTearDown(self):
        db_path = Path("data/test_resume_list.db")
        if db_path.exists():
            db_path.unlink()

    async def test_list_resumes_accepts_string_ids(self):
        resume_id = f"resume-{uuid.uuid4().hex}"
        async with AsyncSessionLocal() as session:
            session.add(
                Resume(
                    id=resume_id,
                    source_hash=resume_id,
                    original_filename="candidate.txt",
                    raw_text="Python FastAPI engineer",
                    structured_data={},
                    status="candidate",
                )
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            result = await list_resumes(
                status="candidate",
                page=1,
                page_size=20,
                session=session,
            )

        matching = [item for item in result if item.id == resume_id]
        self.assertEqual(len(matching), 1)
