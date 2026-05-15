import os
import unittest
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_resume_delete.db"

from sqlalchemy import select, text

from app.api.routes.resumes import delete_resume
from app.database import AsyncSessionLocal, init_db
from app.models.db import Resume, ResumeChunk, ResumePII
from app.services.search import ensure_fts5_tables


class ResumeDeleteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_resume_delete.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()
        async with AsyncSessionLocal() as session:
            await ensure_fts5_tables(session)

    async def asyncTearDown(self):
        db_path = Path("data/test_resume_delete.db")
        if db_path.exists():
            db_path.unlink()

    async def test_delete_resume_removes_chunks_and_fts_rows(self):
        async with AsyncSessionLocal() as session:
            resume = Resume(
                id="resume-delete-1",
                source_hash="resume-delete-1",
                original_filename="candidate.txt",
                raw_text="Python FastAPI engineer",
                structured_data={},
            )
            session.add(resume)
            session.add(
                ResumePII(
                    resume_id="resume-delete-1",
                    encrypted_name="x",
                    encrypted_email="y",
                )
            )
            session.add(
                ResumeChunk(
                    id="chunk-delete-1",
                    resume_id="resume-delete-1",
                    chunk_type="full",
                    chunk_text="Python FastAPI engineer",
                    embedding=None,
                )
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            fts_before = await session.execute(
                text("SELECT count(*) FROM resume_chunks_fts WHERE chunk_id = 'chunk-delete-1'")
            )
            self.assertEqual(fts_before.scalar_one(), 1)

            result = await delete_resume("resume-delete-1", session=session, _=True)
            self.assertEqual(result["deleted"], "resume-delete-1")

        async with AsyncSessionLocal() as session:
            resume_row = await session.execute(
                select(Resume).where(Resume.id == "resume-delete-1")
            )
            chunk_count = await session.execute(
                text("SELECT count(*) FROM resume_chunks WHERE resume_id = 'resume-delete-1'")
            )
            fts_count = await session.execute(
                text("SELECT count(*) FROM resume_chunks_fts WHERE chunk_id = 'chunk-delete-1'")
            )
            self.assertIsNone(resume_row.scalar_one_or_none())
            self.assertEqual(chunk_count.scalar_one(), 0)
            self.assertEqual(fts_count.scalar_one(), 0)
