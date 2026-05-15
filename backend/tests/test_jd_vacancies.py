import os
import unittest
import uuid
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_jd_vacancies.db"

from fastapi import BackgroundTasks
from pydantic import ValidationError
from sqlalchemy import delete as sa_delete

from app.api.routes import jds as jds_routes
from app.api.routes.jds import create_jd, list_jds, update_jd
from app.database import AsyncSessionLocal, engine, init_db
from app.models.db import (
    CandidateOutcome,
    HistoricalHire,
    JDChunk,
    JobDescription,
    MatchResult,
)
from app.models.schemas import JDCreateRequest, JDUpdateRequest

TEST_DB_PATH = Path("data/test_jd_vacancies.db")


async def clear_jd_test_rows():
    async with AsyncSessionLocal.begin() as session:
        await session.execute(sa_delete(CandidateOutcome))
        await session.execute(sa_delete(HistoricalHire))
        await session.execute(sa_delete(MatchResult))
        await session.execute(sa_delete(JDChunk))
        await session.execute(sa_delete(JobDescription))


class JDVacancyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        if Path(engine.url.database or "") == TEST_DB_PATH:
            await engine.dispose()
            if TEST_DB_PATH.exists():
                TEST_DB_PATH.unlink()
        await init_db()
        await clear_jd_test_rows()

    async def asyncTearDown(self):
        await clear_jd_test_rows()
        if Path(engine.url.database or "") == TEST_DB_PATH:
            await engine.dispose()
            if TEST_DB_PATH.exists():
                TEST_DB_PATH.unlink()

    async def test_create_and_list_jd_include_vacancy_count(self):
        async with AsyncSessionLocal() as session:
            created = await create_jd(
                BackgroundTasks(),
                JDCreateRequest(
                    title="Backend Engineer",
                    raw_text="Python APIs",
                    department="Engineering",
                    location="Shanghai",
                    vacancy_count=3,
                ),
                session=session,
                _=True,
            )

        self.assertEqual(created.vacancy_count, 3)

        async with AsyncSessionLocal() as session:
            listed = await list_jds(status="open", page=1, page_size=20, session=session)

        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0].vacancy_count, 3)

    async def test_update_jd_sets_changes_and_clears_vacancy_count(self):
        suffix = uuid.uuid4().hex
        jd_id = f"jd-{suffix}"
        async with AsyncSessionLocal() as session:
            session.add(
                JobDescription(
                    id=jd_id,
                    title="Product Manager",
                    raw_text="Roadmap",
                    department="",
                    location="",
                    vacancy_count=None,
                )
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            updated = await update_jd(
                jd_id,
                JDUpdateRequest(vacancy_count=2),
                session=session,
                _=True,
            )
            self.assertEqual(updated.vacancy_count, 2)

        async with AsyncSessionLocal() as session:
            updated = await update_jd(
                jd_id,
                JDUpdateRequest(vacancy_count=5),
                session=session,
                _=True,
            )
            self.assertEqual(updated.vacancy_count, 5)

        async with AsyncSessionLocal() as session:
            updated = await update_jd(
                jd_id,
                JDUpdateRequest(vacancy_count=None),
                session=session,
                _=True,
            )
            self.assertIsNone(updated.vacancy_count)

    async def test_vacancy_summary_counts_only_open_jds_and_treats_null_as_zero(self):
        async with AsyncSessionLocal() as session:
            session.add_all(
                [
                    JobDescription(id="open-1", title="A", raw_text="A", status="open", vacancy_count=2),
                    JobDescription(id="open-2", title="B", raw_text="B", status="open", vacancy_count=None),
                    JobDescription(id="open-3", title="C", raw_text="C", status="open", vacancy_count=4),
                    JobDescription(id="closed-1", title="D", raw_text="D", status="closed", vacancy_count=99),
                ]
            )
            await session.commit()

        async with AsyncSessionLocal() as session:
            summary = await jds_routes.get_jd_vacancy_summary(session=session)

        self.assertEqual(summary.open_jds, 3)
        self.assertEqual(summary.jds_with_vacancy_count, 2)
        self.assertEqual(summary.jds_without_vacancy_count, 1)
        self.assertEqual(summary.total_vacancies, 6)

    async def test_vacancy_summary_returns_zeroes_when_no_open_jds(self):
        async with AsyncSessionLocal() as session:
            summary = await jds_routes.get_jd_vacancy_summary(session=session)

        self.assertEqual(summary.open_jds, 0)
        self.assertEqual(summary.jds_with_vacancy_count, 0)
        self.assertEqual(summary.jds_without_vacancy_count, 0)
        self.assertEqual(summary.total_vacancies, 0)

    def test_negative_vacancy_count_is_rejected(self):
        with self.assertRaises(ValidationError):
            JDCreateRequest(title="Bad", raw_text="Bad", vacancy_count=-1)

        with self.assertRaises(ValidationError):
            JDUpdateRequest(vacancy_count=-1)

    def test_vacancy_summary_route_is_registered_before_jd_detail_route(self):
        from app.main import app

        paths = [route.path for route in app.routes]
        summary_index = paths.index("/api/jds/vacancies/summary")
        detail_index = paths.index("/api/jds/{jd_id}")
        self.assertLess(summary_index, detail_index)
