import os
import unittest
import uuid
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_jd_vacancies.db"

from fastapi import BackgroundTasks
from pydantic import ValidationError
from sqlalchemy import delete as sa_delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import jds as jds_routes
from app.api.routes.jds import create_jd, list_jds, update_jd
from app.models.db import (
    Base,
    CandidateOutcome,
    HistoricalHire,
    JDChunk,
    JobDescription,
    MatchResult,
)
from app.models.schemas import JDCreateRequest, JDUpdateRequest

TEST_DB_PATH = Path("data/test_jd_vacancies.db")
TEST_ID_PREFIX = "jd-vacancy-test-"
test_engine = create_async_engine(f"sqlite+aiosqlite:///{TEST_DB_PATH}", echo=False)
TestSessionLocal = sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def init_test_db():
    TEST_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def clear_jd_test_rows(jd_ids: set[str] | None = None):
    explicit_ids = jd_ids or set()
    async with TestSessionLocal.begin() as session:
        target_jds = select(JobDescription.id).where(
            or_(
                JobDescription.id.like(f"{TEST_ID_PREFIX}%"),
                JobDescription.id.in_(explicit_ids),
            )
        )
        await session.execute(sa_delete(CandidateOutcome).where(CandidateOutcome.jd_id.in_(target_jds)))
        await session.execute(sa_delete(HistoricalHire).where(HistoricalHire.jd_id.in_(target_jds)))
        await session.execute(sa_delete(MatchResult).where(MatchResult.jd_id.in_(target_jds)))
        await session.execute(sa_delete(JDChunk).where(JDChunk.jd_id.in_(target_jds)))
        await session.execute(
            sa_delete(JobDescription).where(
                or_(
                    JobDescription.id.like(f"{TEST_ID_PREFIX}%"),
                    JobDescription.id.in_(explicit_ids),
                )
            )
        )


class JDVacancyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.created_jd_ids: set[str] = set()
        await test_engine.dispose()
        if TEST_DB_PATH.exists():
            TEST_DB_PATH.unlink()
        await init_test_db()
        await clear_jd_test_rows()

    async def asyncTearDown(self):
        await clear_jd_test_rows(self.created_jd_ids)
        await test_engine.dispose()
        if TEST_DB_PATH.exists():
            TEST_DB_PATH.unlink()

    async def test_create_and_list_jd_include_vacancy_count(self):
        async with TestSessionLocal() as session:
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

        self.created_jd_ids.add(created.id)
        self.assertEqual(created.vacancy_count, 3)

        async with TestSessionLocal() as session:
            listed = await list_jds(status="open", page=1, page_size=100, session=session)

        listed_by_id = {jd.id: jd for jd in listed}
        self.assertIn(created.id, listed_by_id)
        self.assertEqual(listed_by_id[created.id].vacancy_count, 3)

    async def test_update_jd_sets_changes_and_clears_vacancy_count(self):
        suffix = uuid.uuid4().hex
        jd_id = f"{TEST_ID_PREFIX}update-{suffix}"
        async with TestSessionLocal() as session:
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

        async with TestSessionLocal() as session:
            updated = await update_jd(
                jd_id,
                JDUpdateRequest(vacancy_count=2),
                session=session,
                _=True,
            )
            self.assertEqual(updated.vacancy_count, 2)

        async with TestSessionLocal() as session:
            updated = await update_jd(
                jd_id,
                JDUpdateRequest(vacancy_count=5),
                session=session,
                _=True,
            )
            self.assertEqual(updated.vacancy_count, 5)

        async with TestSessionLocal() as session:
            updated = await update_jd(
                jd_id,
                JDUpdateRequest(vacancy_count=None),
                session=session,
                _=True,
            )
            self.assertIsNone(updated.vacancy_count)

    async def test_vacancy_summary_counts_only_open_jds_and_treats_null_as_zero(self):
        async with TestSessionLocal() as session:
            session.add_all(
                [
                    JobDescription(
                        id=f"{TEST_ID_PREFIX}open-1",
                        title="A",
                        raw_text="A",
                        status="open",
                        vacancy_count=2,
                    ),
                    JobDescription(
                        id=f"{TEST_ID_PREFIX}open-2",
                        title="B",
                        raw_text="B",
                        status="open",
                        vacancy_count=None,
                    ),
                    JobDescription(
                        id=f"{TEST_ID_PREFIX}open-3",
                        title="C",
                        raw_text="C",
                        status="open",
                        vacancy_count=4,
                    ),
                    JobDescription(
                        id=f"{TEST_ID_PREFIX}closed-1",
                        title="D",
                        raw_text="D",
                        status="closed",
                        vacancy_count=99,
                    ),
                ]
            )
            await session.commit()

        async with TestSessionLocal() as session:
            summary = await jds_routes.get_jd_vacancy_summary(session=session)

        self.assertEqual(summary.open_jds, 3)
        self.assertEqual(summary.jds_with_vacancy_count, 2)
        self.assertEqual(summary.jds_without_vacancy_count, 1)
        self.assertEqual(summary.total_vacancies, 6)

    async def test_vacancy_summary_returns_zeroes_when_no_open_jds(self):
        existing_jd_id = f"{TEST_ID_PREFIX}closed-only"
        async with TestSessionLocal() as session:
            session.add(
                JobDescription(
                    id=existing_jd_id,
                    title="Closed",
                    raw_text="Closed",
                    status="closed",
                    vacancy_count=5,
                )
            )
            await session.commit()

        async with TestSessionLocal() as session:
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
