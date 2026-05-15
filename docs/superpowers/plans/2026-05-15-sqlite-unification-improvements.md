# SQLite + sqlite-vec Unification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make SQLite + sqlite-vec the single supported database path, then implement the related reliability, security, timeout, scoring, and developer workflow improvements identified in the full project review.

**Architecture:** The backend should own one coherent persistence stack: SQLAlchemy async with `sqlite+aiosqlite`, SQLite WAL/foreign keys, sqlite-vec BLOB embeddings, and FTS5 virtual tables/triggers. Docker and local development should both mount a SQLite data directory and run the same application code path. Behavioral fixes should be covered with focused unit/integration tests before implementation.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2 async, aiosqlite, sqlite-vec, Alembic for SQLite schema management, unittest/pytest-compatible tests, React 18, Vite 6.

---

## File Map

- Modify `backend/requirements.txt`: replace PostgreSQL-only dependencies with SQLite dependencies.
- Modify `backend/.env.example`: make SQLite URL the documented default and add missing runtime parameters.
- Modify `docker-compose.yml`: remove PostgreSQL service and mount SQLite data/model directories into the API container.
- Modify `backend/Dockerfile`: install runtime libraries needed by sqlite-vec/sentence-transformers and keep image aligned with requirements.
- Modify `backend/app/config.py`: add environment mode, explicit dev auth bypass, resume LLM timeout, and production validation helpers.
- Modify `backend/app/database.py`: make SQLite assumptions explicit, fail fast on non-SQLite URLs, keep sqlite-vec loading guarded and testable.
- Replace `backend/alembic/versions/0001_initial_schema.py`: SQLite-compatible baseline using string IDs, JSON, BLOB embeddings, and constraints.
- Modify `backend/alembic/versions/0002_candidate_outcomes.py`: SQLite-compatible backfill syntax.
- Modify `backend/app/main.py`: run config validation at startup and fix readiness semantics.
- Modify `backend/app/middleware/auth.py`: require explicit dev bypass instead of silently allowing all empty-key deployments.
- Modify `backend/app/api/routes/resumes.py`: add resume parse timeout and align raw/redacted PII behavior.
- Modify `backend/app/api/routes/matches.py`: calibrate fallback ranking scores and preserve benchmark counts in persisted/listed results if needed.
- Modify `backend/app/api/routes/historical.py`: remove duplicate status assignment and clarify outcome conflict behavior.
- Modify `backend/app/services/search.py`: keep FTS5/table creation idempotent but move schema responsibilities toward migrations where practical.
- Modify `frontend/vite.config.ts`: align dev proxy with backend port 8000 or env-driven target.
- Modify `Makefile`: add backend test command from correct working directory and update Docker/migration comments.
- Create or modify backend tests under `backend/tests/`: database config, app import, auth policy, resume timeout, readiness, fallback scoring, SQLite migration smoke.
- Optionally modify `README.md` and `docs/FULL_PROJECT_REVIEW_REPORT_2026-05-15.md`: document the completed SQLite route after implementation.

---

## Task 1: Lock Dependencies And Environment Defaults To SQLite

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/.env.example`
- Modify: `docker-compose.yml`
- Modify: `backend/Dockerfile`
- Test: `backend/tests/test_runtime_dependencies.py`

- [ ] **Step 1: Write failing dependency/config test**

Create `backend/tests/test_runtime_dependencies.py`:

```python
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class RuntimeDependencyConfigTests(unittest.TestCase):
    def test_requirements_include_sqlite_runtime_and_exclude_postgres_runtime(self):
        requirements = (ROOT / "backend" / "requirements.txt").read_text()

        self.assertIn("aiosqlite", requirements)
        self.assertIn("sqlite-vec", requirements)
        self.assertNotIn("asyncpg", requirements)
        self.assertNotIn("pgvector", requirements)

    def test_env_example_documents_sqlite_default(self):
        env_example = (ROOT / "backend" / ".env.example").read_text()

        self.assertIn("DATABASE_URL=sqlite+aiosqlite:///data/agent_ta.db", env_example)
        self.assertIn("ALLOW_UNAUTHENTICATED_DEV=true", env_example)
        self.assertIn("RESUME_EXTRACT_TIMEOUT_SECONDS=", env_example)

    def test_docker_compose_does_not_define_postgres_service(self):
        compose = (ROOT / "docker-compose.yml").read_text()

        self.assertNotIn("pgvector/pgvector", compose)
        self.assertNotIn("POSTGRES_", compose)
        self.assertIn("sqlite+aiosqlite:////app/data/agent_ta.db", compose)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_runtime_dependencies -v
```

Expected: FAIL because requirements/env/docker still reference PostgreSQL and do not include SQLite runtime packages.

- [ ] **Step 3: Update dependencies and env defaults**

Edit `backend/requirements.txt` to include:

```txt
fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy[asyncio]==2.0.36
aiosqlite==0.20.0
alembic==1.14.1
pydantic==2.10.4
pydantic-settings==2.7.1
python-multipart==0.0.19
sentence-transformers==3.3.1
pymupdf==1.25.1
python-docx==1.1.2
httpx==0.28.1
cryptography==44.0.0
sqlite-vec==0.1.6
tenacity==9.0.0
```

Edit `backend/.env.example` so the database and new controls are:

```env
DATABASE_URL=sqlite+aiosqlite:///data/agent_ta.db
ENVIRONMENT=development
ALLOW_UNAUTHENTICATED_DEV=true
AUTH_API_KEY=
RESUME_EXTRACT_TIMEOUT_SECONDS=30
JD_EXTRACT_TIMEOUT_SECONDS=6
MATCH_RANK_TIMEOUT_SECONDS=90
```

Edit `docker-compose.yml` to keep only the API service:

```yaml
version: "3.9"

services:
  api:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: sqlite+aiosqlite:////app/data/agent_ta.db
      ENVIRONMENT: ${ENVIRONMENT:-development}
      ALLOW_UNAUTHENTICATED_DEV: ${ALLOW_UNAUTHENTICATED_DEV:-true}
      AUTH_API_KEY: ${AUTH_API_KEY:-}
      DEEPSEEK_API_KEY: ${DEEPSEEK_API_KEY:-}
      DEEPSEEK_BASE_URL: ${DEEPSEEK_BASE_URL:-https://api.deepseek.com}
      DEEPSEEK_MODEL: ${DEEPSEEK_MODEL:-deepseek-chat}
      LOCAL_EMBEDDING_MODEL_PATH: ${LOCAL_EMBEDDING_MODEL_PATH:-}
    volumes:
      - ./backend:/app
      - ./backend/data:/app/data
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Keep `backend/Dockerfile` simple, but ensure it installs requirements after they include `aiosqlite` and `sqlite-vec`. Add system packages only if local docker build proves they are required.

- [ ] **Step 4: Run dependency/config test**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_runtime_dependencies -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/requirements.txt backend/.env.example docker-compose.yml backend/Dockerfile backend/tests/test_runtime_dependencies.py
git commit -m "chore: align runtime dependencies with sqlite"
```

---

## Task 2: Fail Fast On Non-SQLite Database URLs

**Files:**
- Modify: `backend/app/database.py`
- Test: `backend/tests/test_database_config.py`

- [ ] **Step 1: Write failing database URL test**

Create `backend/tests/test_database_config.py`:

```python
import unittest

from app.database import validate_sqlite_database_url


class DatabaseConfigTests(unittest.TestCase):
    def test_accepts_sqlite_aiosqlite_urls(self):
        validate_sqlite_database_url("sqlite+aiosqlite:///data/agent_ta.db")
        validate_sqlite_database_url("sqlite+aiosqlite:////app/data/agent_ta.db")

    def test_rejects_postgresql_urls(self):
        with self.assertRaisesRegex(RuntimeError, "SQLite"):
            validate_sqlite_database_url("postgresql+asyncpg://agent_ta:dev@db/agent_ta")
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_database_config -v
```

Expected: FAIL because `validate_sqlite_database_url` does not exist.

- [ ] **Step 3: Implement validation and safer path handling**

In `backend/app/database.py`, add:

```python
def validate_sqlite_database_url(database_url: str) -> None:
    if not database_url.startswith("sqlite+aiosqlite:///"):
        raise RuntimeError(
            "Agent_TA is configured for SQLite + sqlite-vec only. "
            f"Received DATABASE_URL={database_url!r}."
        )
```

Call it before creating the engine:

```python
validate_sqlite_database_url(settings.database_url)
```

Keep `_on_connect` SQLite-specific, but make the failure message explicit if sqlite-vec loading fails.

- [ ] **Step 4: Run test and existing backend tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_database_config -v
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/database.py backend/tests/test_database_config.py
git commit -m "fix: enforce sqlite database configuration"
```

---

## Task 3: Replace Alembic Baseline With SQLite-Compatible Schema

**Files:**
- Replace: `backend/alembic/versions/0001_initial_schema.py`
- Modify: `backend/alembic/versions/0002_candidate_outcomes.py`
- Test: `backend/tests/test_sqlite_schema.py`

- [ ] **Step 1: Write failing schema smoke test**

Create `backend/tests/test_sqlite_schema.py`:

```python
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path


class SQLiteSchemaTests(unittest.TestCase):
    def test_alembic_migrations_apply_to_sqlite_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "migration.db"
            command = (
                f"cd {Path(__file__).resolve().parents[1]} && "
                f"DATABASE_URL=sqlite+aiosqlite:///{db_path} "
                f"venv/bin/alembic upgrade head"
            )
            self.assertEqual(os.system(command), 0)

            conn = sqlite3.connect(db_path)
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
                )
            }
            conn.close()

        self.assertIn("resumes", tables)
        self.assertIn("resume_chunks", tables)
        self.assertIn("candidate_outcomes", tables)
        self.assertIn("match_results", tables)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_sqlite_schema -v
```

Expected: FAIL because migration uses PostgreSQL extensions/types.

- [ ] **Step 3: Rewrite SQLite migration**

In `0001_initial_schema.py`, remove `pgvector` import and PostgreSQL extension/index SQL. Use `sa.String(36)` primary keys and `sa.LargeBinary()` for embeddings. Keep check/unique constraints.

In `0002_candidate_outcomes.py`, replace PostgreSQL `ON CONFLICT` form with SQLite-compatible `INSERT OR IGNORE INTO candidate_outcomes (...) SELECT ... FROM historical_hires`.

Do not create FTS5 virtual tables in Alembic unless migration tests run with sqlite-vec/FTS available reliably. Keep `ensure_fts5_tables()` for runtime idempotent creation in this iteration.

- [ ] **Step 4: Run schema and backend tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_sqlite_schema -v
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/alembic/versions/0001_initial_schema.py backend/alembic/versions/0002_candidate_outcomes.py backend/tests/test_sqlite_schema.py
git commit -m "fix: make alembic migrations sqlite compatible"
```

---

## Task 4: Make Auth Bypass Explicit And Validate Production Config

**Files:**
- Modify: `backend/app/config.py`
- Modify: `backend/app/middleware/auth.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_auth_config.py`

- [ ] **Step 1: Write failing auth policy tests**

Create `backend/tests/test_auth_config.py`:

```python
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.config import settings, validate_runtime_settings
from app.middleware.auth import require_auth


class AuthConfigTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_auth_key_requires_explicit_dev_bypass(self):
        with patch.object(settings, "auth_api_key", ""), patch.object(
            settings, "allow_unauthenticated_dev", False, create=True
        ):
            with self.assertRaises(HTTPException) as ctx:
                await require_auth(None)
        self.assertEqual(ctx.exception.status_code, 401)

    async def test_empty_auth_key_allowed_when_dev_bypass_enabled(self):
        with patch.object(settings, "auth_api_key", ""), patch.object(
            settings, "allow_unauthenticated_dev", True, create=True
        ):
            self.assertTrue(await require_auth(None))

    def test_production_rejects_default_pii_key(self):
        with patch.object(settings, "environment", "production", create=True), patch.object(
            settings, "pii_encryption_key", "dev-only-change-in-production-32bytes!"
        ), patch.object(settings, "auth_api_key", "secret"):
            with self.assertRaisesRegex(RuntimeError, "PII_ENCRYPTION_KEY"):
                validate_runtime_settings()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_auth_config -v
```

Expected: FAIL because new settings and validation helper do not exist.

- [ ] **Step 3: Implement explicit auth and config validation**

In `backend/app/config.py`, add:

```python
environment: str = "development"
allow_unauthenticated_dev: bool = True
resume_extract_timeout_seconds: float = 30.0
```

Add:

```python
def validate_runtime_settings() -> None:
    if settings.environment.lower() == "production":
        if not settings.auth_api_key:
            raise RuntimeError("AUTH_API_KEY is required in production")
        if settings.pii_encryption_key == "dev-only-change-in-production-32bytes!":
            raise RuntimeError("PII_ENCRYPTION_KEY must be changed in production")
```

In `require_auth`, replace empty-key bypass with:

```python
if not settings.auth_api_key and settings.allow_unauthenticated_dev:
    return True
if not settings.auth_api_key:
    raise HTTPException(status_code=401, detail="Authentication is not configured")
```

Call `validate_runtime_settings()` near the beginning of `lifespan`.

- [ ] **Step 4: Run tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_auth_config -v
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/config.py backend/app/middleware/auth.py backend/app/main.py backend/tests/test_auth_config.py
git commit -m "fix: make auth bypass explicit"
```

---

## Task 5: Add Resume LLM Timeout And Fix Readiness Semantics

**Files:**
- Modify: `backend/app/api/routes/resumes.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_resume_timeout_and_readiness.py`

- [ ] **Step 1: Write failing timeout/readiness tests**

Create `backend/tests/test_resume_timeout_and_readiness.py` with focused helper-level tests. Patch `deepseek.chat_json` in `upload_resume` only if the route remains manageable; otherwise extract a helper `_parse_resume_with_timeout`.

```python
import asyncio
import unittest
from unittest.mock import patch

from app.api.routes.resumes import _parse_resume_with_timeout
from app.config import settings
from app.models.schemas import ParsedResume


class ResumeTimeoutReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def test_resume_parse_returns_empty_structured_data_on_timeout(self):
        async def slow_call(*args, **kwargs):
            await asyncio.sleep(0.2)
            return {"summary": "too slow"}

        with patch("app.api.routes.resumes.deepseek.chat_json", side_effect=slow_call), patch.object(
            settings, "resume_extract_timeout_seconds", 0.01, create=True
        ):
            structured, confidence = await _parse_resume_with_timeout("candidate text")

        self.assertIsInstance(structured, ParsedResume)
        self.assertEqual(confidence, 0.0)
        self.assertEqual(structured.summary, "")
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_resume_timeout_and_readiness -v
```

Expected: FAIL because helper does not exist.

- [ ] **Step 3: Implement timeout helper and readiness fix**

In `resumes.py`, extract DeepSeek parsing into:

```python
async def _parse_resume_with_timeout(redacted_text: str) -> tuple[ParsedResume, float]:
    try:
        result = await asyncio.wait_for(
            deepseek.chat_json(
                system_prompt=SYSTEM_PROMPT,
                user_message=USER_MESSAGE_TEMPLATE.format(resume_text=redacted_text),
            ),
            timeout=settings.resume_extract_timeout_seconds,
        )
        structured_data = ParsedResume(**result)
        return structured_data, _calc_parse_confidence(structured_data)
    except asyncio.TimeoutError:
        logger.warning("DeepSeek resume parsing timed out")
        return ParsedResume(), 0.0
    except Exception as e:
        logger.warning(f"DeepSeek 简历解析失败，使用空结构: {e}")
        return ParsedResume(), 0.0
```

Use this helper inside `upload_resume`.

In `main.py`, change readiness so it does not require lazy-loaded model state:

```python
embedding_available = emb_svc.is_loaded or emb_svc.is_available
ready = embedding_available
```

- [ ] **Step 4: Run tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_resume_timeout_and_readiness -v
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/routes/resumes.py backend/app/main.py backend/tests/test_resume_timeout_and_readiness.py
git commit -m "fix: add resume parsing timeout"
```

---

## Task 6: Calibrate Fallback Match Scores

**Files:**
- Modify: `backend/app/api/routes/matches.py`
- Test: `backend/tests/test_match_scoring.py`

- [ ] **Step 1: Write failing fallback scoring test**

Create `backend/tests/test_match_scoring.py`:

```python
import unittest

from app.api.routes.matches import _build_fallback_ranking


class MatchScoringTests(unittest.TestCase):
    def test_fallback_scores_are_rank_based_not_raw_rrf_scaled(self):
        candidates = [
            {"resume_id": "r1", "score": 0.012},
            {"resume_id": "r2", "score": 0.010},
            {"resume_id": "r3", "score": 0.008},
        ]
        gate_map = {
            "r1": {"must_have_pass": True, "failed_requirements": [], "score_cap": None},
            "r2": {"must_have_pass": True, "failed_requirements": [], "score_cap": None},
            "r3": {"must_have_pass": True, "failed_requirements": [], "score_cap": None},
        }

        ranked = _build_fallback_ranking(candidates, gate_map)

        self.assertEqual([item["resume_id"] for item in ranked], ["r1", "r2", "r3"])
        self.assertGreaterEqual(ranked[0]["overall_score"], 80)
        self.assertGreater(ranked[0]["overall_score"], ranked[-1]["overall_score"])
        self.assertNotEqual(ranked[0]["decision"], "not_qualified")
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_match_scoring -v
```

Expected: FAIL because current fallback score is `score * 100`.

- [ ] **Step 3: Implement rank-based fallback score**

In `matches.py`, add:

```python
def _fallback_score_for_rank(index: int, total: int) -> float:
    if total <= 1:
        return 82.0
    high = 85.0
    low = 55.0
    return round(high - ((high - low) * index / (total - 1)), 1)
```

Use it in `_build_fallback_ranking` and omitted-candidate fallback instead of `retrieval_score * 100`.

- [ ] **Step 4: Run tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_match_scoring -v
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/routes/matches.py backend/tests/test_match_scoring.py
git commit -m "fix: calibrate fallback match scores"
```

---

## Task 7: Clean Historical Outcome Consistency

**Files:**
- Modify: `backend/app/api/routes/historical.py`
- Test: `backend/tests/test_historical_outcomes.py`

- [ ] **Step 1: Write behavior test for duplicate outcome conflict**

Create `backend/tests/test_historical_outcomes.py`:

```python
import os
import unittest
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
        async with AsyncSessionLocal() as session:
            session.add(JobDescription(id="jd-1", title="Backend", raw_text="Python"))
            session.add(Resume(id="resume-1", source_hash="resume-1", original_filename="r.txt", raw_text="Python"))
            session.add(CandidateOutcome(jd_id="jd-1", resume_id="resume-1", outcome="hired"))
            await session.commit()

        async with AsyncSessionLocal() as session:
            with self.assertRaises(HTTPException) as ctx:
                await create_historical_hire(
                    HistoricalHireCreate(jd_id="jd-1", resume_id="resume-1"),
                    session=session,
                    _=True,
                )

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("Outcome", str(ctx.exception.detail))
```

- [ ] **Step 2: Run test to verify it fails or exposes unclear behavior**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_historical_outcomes -v
```

Expected: FAIL until route distinguishes existing outcome conflicts.

- [ ] **Step 3: Implement cleanup**

Remove duplicate `resume.status = "hired"`.

Before adding `CandidateOutcome`, query for existing outcome for `(jd_id, resume_id)`. If it exists, raise:

```python
raise HTTPException(409, "Outcome already exists for this JD and resume")
```

Then add `HistoricalHire` and `CandidateOutcome` only when neither conflicts.

- [ ] **Step 4: Run tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_historical_outcomes -v
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/routes/historical.py backend/tests/test_historical_outcomes.py
git commit -m "fix: clarify historical outcome conflicts"
```

---

## Task 8: Fix Frontend Proxy And Developer Commands

**Files:**
- Modify: `frontend/vite.config.ts`
- Modify: `Makefile`
- Test: `backend/tests/test_developer_commands.py`

- [ ] **Step 1: Write failing static workflow test**

Create `backend/tests/test_developer_commands.py`:

```python
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class DeveloperCommandTests(unittest.TestCase):
    def test_vite_proxy_matches_backend_port(self):
        vite_config = (ROOT / "frontend" / "vite.config.ts").read_text()
        self.assertIn("localhost:8000", vite_config)
        self.assertNotIn("localhost:8001", vite_config)

    def test_makefile_has_backend_test_target(self):
        makefile = (ROOT / "Makefile").read_text()
        self.assertIn("test-backend:", makefile)
        self.assertIn("cd backend && venv/bin/python -m unittest discover -s tests", makefile)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_developer_commands -v
```

Expected: FAIL because proxy is 8001 and target does not exist.

- [ ] **Step 3: Update Vite and Makefile**

Change `frontend/vite.config.ts` proxy to:

```ts
"/api": "http://localhost:8000",
```

Add Makefile targets:

```make
.PHONY: test test-backend test-frontend

test: test-backend typecheck  ## Run backend tests and frontend typecheck

test-backend:  ## Run backend unit tests
	cd backend && venv/bin/python -m unittest discover -s tests
```

- [ ] **Step 4: Run tests and frontend build**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_developer_commands -v
make test-backend
cd frontend && npm run build
```

Expected: PASS, frontend build still passes with existing chunk warning.

- [ ] **Step 5: Commit**

```bash
git add frontend/vite.config.ts Makefile backend/tests/test_developer_commands.py
git commit -m "chore: fix local developer commands"
```

---

## Task 9: Add App Import And SQLite Runtime Smoke Test

**Files:**
- Create: `backend/tests/test_app_smoke.py`
- Possibly modify: `backend/app/main.py`, `backend/app/database.py`

- [ ] **Step 1: Write smoke tests**

Create `backend/tests/test_app_smoke.py`:

```python
import unittest


class AppSmokeTests(unittest.TestCase):
    def test_fastapi_app_imports(self):
        from app.main import app

        self.assertEqual(app.title, "Agent_TA - HR 人才招聘智能助手")

    def test_database_engine_uses_sqlite(self):
        from app.database import engine

        self.assertEqual(engine.url.drivername, "sqlite+aiosqlite")
```

- [ ] **Step 2: Run smoke tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_app_smoke -v
```

Expected: PASS after earlier tasks. If it fails, fix the specific import/config issue before proceeding.

- [ ] **Step 3: Run full backend test suite**

Run:

```bash
cd backend && venv/bin/python -m unittest discover -s tests
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add backend/tests/test_app_smoke.py backend/app/main.py backend/app/database.py
git commit -m "test: add app sqlite smoke coverage"
```

---

## Task 10: Documentation Update And Final Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/FULL_PROJECT_REVIEW_REPORT_2026-05-15.md`
- Optional Modify: `AGENTS.md` only if project instructions need exact command updates

- [ ] **Step 1: Update README commands and architecture note**

Document SQLite as the single path:

```markdown
Backend database: SQLite + sqlite-vec + FTS5.

Local backend:
cd backend
venv/bin/alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

Tests:
make test-backend
```

Remove or rewrite PostgreSQL/pgvector setup references.

- [ ] **Step 2: Update review report status**

Append a short “Implementation follow-up” section to `docs/FULL_PROJECT_REVIEW_REPORT_2026-05-15.md` listing which P0/P1/P2 items were addressed and which remain.

- [ ] **Step 3: Run full verification**

Run:

```bash
make test-backend
cd frontend && npm run build
cd backend && venv/bin/alembic upgrade head
```

Expected:

```text
Backend tests: OK
Frontend build: built successfully, possible chunk-size warning accepted
Alembic: upgraded to head
```

- [ ] **Step 4: Commit**

```bash
git add README.md docs/FULL_PROJECT_REVIEW_REPORT_2026-05-15.md
git commit -m "docs: document sqlite runtime path"
```

---

## Self-Review

Spec coverage:
- SQLite + sqlite-vec unification is covered by Tasks 1-3 and 9.
- Deployment/runtime consistency is covered by Tasks 1, 2, 8, and 10.
- Security/auth/PII startup risk is covered by Task 4.
- Resume LLM timeout and readiness are covered by Task 5.
- Retrieval fallback scoring is covered by Task 6.
- Historical outcome consistency is covered by Task 7.
- Developer workflow and verification are covered by Tasks 8-10.

Known remaining follow-up after this plan:
- Decide whether `resumes.raw_text` should be encrypted or replaced with redacted text. Task 4 validates startup safety, but storage policy may need a separate data migration and UI change.
- Add browser-level frontend tests after backend API stabilizes.
- Add offline matching evaluation/backtesting once enough historical outcomes exist.

Execution recommendation:
- Use subagent-driven development if available, one task per worker/checkpoint.
- If executing inline, complete tasks in order. Do not start Task 3 before Task 1-2 pass because migration behavior depends on the finalized SQLite runtime stack.
