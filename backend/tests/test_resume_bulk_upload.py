import io
import os
import unittest
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_resume_bulk_upload.db"

from fastapi import BackgroundTasks, UploadFile

from app.api.routes.resumes import bulk_upload_resumes
from app.database import AsyncSessionLocal, init_db


def make_upload(name: str, content: bytes) -> UploadFile:
    return UploadFile(filename=name, file=io.BytesIO(content))


class ResumeBulkUploadTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_resume_bulk_upload.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()

    async def asyncTearDown(self):
        db_path = Path("data/test_resume_bulk_upload.db")
        if db_path.exists():
            db_path.unlink()

    async def test_bulk_upload_allows_partial_success(self):
        files = [
            make_upload("ok-1.txt", b"Alice Python engineer"),
            make_upload("bad.exe", b"not supported"),
            make_upload("ok-2.txt", b"Bob planner"),
        ]

        async with AsyncSessionLocal() as session:
            result = await bulk_upload_resumes(
                BackgroundTasks(),
                files=files,
                session=session,
                _=True,
            )

        self.assertEqual(result.total, 3)
        self.assertEqual(result.succeeded, 2)
        self.assertEqual(result.failed, 1)
        self.assertEqual(len(result.results), 3)
        self.assertEqual([item.ok for item in result.results], [True, False, True])

    async def test_bulk_upload_reports_duplicate_without_aborting_batch(self):
        duplicate = b"same content"
        first = [make_upload("dup-a.txt", duplicate)]
        second = [
            make_upload("dup-b.txt", duplicate),
            make_upload("ok.txt", b"unique content"),
        ]

        async with AsyncSessionLocal() as session:
            await bulk_upload_resumes(
                BackgroundTasks(),
                files=first,
                session=session,
                _=True,
            )

        async with AsyncSessionLocal() as session:
            result = await bulk_upload_resumes(
                BackgroundTasks(),
                files=second,
                session=session,
                _=True,
            )

        self.assertEqual(result.succeeded, 1)
        self.assertEqual(result.failed, 1)
        self.assertIn("重复", result.results[0].error_message)
