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

        # Reset database engine and session maker to ensure correct test DB isolation
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        import app.database
        
        app.database.settings.database_url = "sqlite+aiosqlite:///data/test_resume_bulk_upload.db"
        app.database.engine = create_async_engine(app.database.settings.database_url, echo=False)
        app.database.AsyncSessionLocal = sessionmaker(
            app.database.engine, class_=AsyncSession, expire_on_commit=False
        )
        
        from sqlalchemy import event
        @event.listens_for(app.database.engine.sync_engine, "connect")
        def _new_on_connect(dbapi_connection, _connection_record):
            import sqlite_vec
            raw_conn = dbapi_connection._connection._connection
            raw_conn.enable_load_extension(True)
            sqlite_vec.load(raw_conn)
            raw_conn.enable_load_extension(False)
            raw_conn.execute("PRAGMA journal_mode=WAL")
            raw_conn.execute("PRAGMA foreign_keys=ON")
            
        global AsyncSessionLocal
        AsyncSessionLocal = app.database.AsyncSessionLocal

        await app.database.init_db()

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
