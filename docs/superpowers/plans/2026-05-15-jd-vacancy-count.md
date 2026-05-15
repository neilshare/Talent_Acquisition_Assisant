# JD Vacancy Count Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add optional vacancy counts to JD management, including per-JD storage, edit support, list display, and a button-driven open-JD vacancy summary.

**Architecture:** Store `vacancy_count` as a nullable integer on `jds`, expose it through existing JD request/response schemas, and add a dedicated summary endpoint before the dynamic `/{jd_id}` route. The frontend keeps the feature inside `JDPage` and `JDCreateModal`, using existing API client, Mantine controls, notifications, and i18n conventions.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy async, Alembic, SQLite, Pydantic v2, React 18, TypeScript, Vite, Mantine v7, i18next.

---

## File Structure

- Create `backend/alembic/versions/0003_jd_vacancy_count.py`: SQLite migration adding nullable `jds.vacancy_count`.
- Create `backend/tests/test_jd_vacancies.py`: endpoint/schema regression tests for create, update, list, summary, and negative validation.
- Modify `backend/tests/test_sqlite_schema.py`: assert migrations create `jds.vacancy_count`.
- Modify `backend/app/models/db.py`: add ORM column on `JobDescription`.
- Modify `backend/app/models/schemas.py`: add request/response fields and summary response model.
- Modify `backend/app/api/routes/jds.py`: persist/return vacancy count and add summary route.
- Modify `frontend/src/api/types.ts`: add `JDResponse.vacancy_count` and `JDVacancySummary`.
- Modify `frontend/src/api/jds.ts`: accept vacancy fields and add summary API function.
- Modify `frontend/src/pages/JDPage/JDCreateModal.tsx`: add optional numeric input during JD creation.
- Modify `frontend/src/pages/JDPage/index.tsx`: add list column, edit input, query button, and summary modal.
- Modify `frontend/src/i18n/zh.json` and `frontend/src/i18n/en.json`: add labels for the new UI.

---

### Task 1: Backend Schema and Migration

**Files:**
- Create: `backend/alembic/versions/0003_jd_vacancy_count.py`
- Modify: `backend/app/models/db.py`
- Modify: `backend/tests/test_sqlite_schema.py`

- [ ] **Step 1: Write the failing migration/schema test**

Add this assertion to `backend/tests/test_sqlite_schema.py` after the existing table assertions:

```python
            jd_columns = {
                row[1]
                for row in conn.execute("PRAGMA table_info(jds)")
            }
```

Then add this assertion after the `self.assertIn("match_results", tables)` line:

```python
        self.assertIn("vacancy_count", jd_columns)
```

- [ ] **Step 2: Run the migration test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_sqlite_schema.SQLiteSchemaTests.test_alembic_migrations_apply_to_sqlite_database
```

Expected: FAIL because `vacancy_count` is not present in migrated `jds`.

- [ ] **Step 3: Add the Alembic migration**

Create `backend/alembic/versions/0003_jd_vacancy_count.py`:

```python
"""add jd vacancy count

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "jds",
        sa.Column("vacancy_count", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("jds", "vacancy_count")
```

- [ ] **Step 4: Add the ORM column**

In `backend/app/models/db.py`, add this field to `JobDescription` after `location`:

```python
    vacancy_count = Column(Integer, nullable=True)
```

- [ ] **Step 5: Run the migration test to verify it passes**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_sqlite_schema.SQLiteSchemaTests.test_alembic_migrations_apply_to_sqlite_database
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/alembic/versions/0003_jd_vacancy_count.py backend/app/models/db.py backend/tests/test_sqlite_schema.py
git commit -m "feat: add jd vacancy count schema"
```

---

### Task 2: Backend API Schemas and Summary Route Tests

**Files:**
- Create: `backend/tests/test_jd_vacancies.py`
- Modify: `backend/app/models/schemas.py`

- [ ] **Step 1: Write failing backend tests**

Create `backend/tests/test_jd_vacancies.py`:

```python
import os
import unittest
import uuid
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_jd_vacancies.db"

from fastapi import BackgroundTasks
from pydantic import ValidationError

from app.api.routes.jds import create_jd, get_jd_vacancy_summary, list_jds, update_jd
from app.database import AsyncSessionLocal, init_db
from app.models.db import JobDescription
from app.models.schemas import JDCreateRequest, JDUpdateRequest


class JDVacancyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        db_path = Path("data/test_jd_vacancies.db")
        if db_path.exists():
            db_path.unlink()
        await init_db()

    async def asyncTearDown(self):
        db_path = Path("data/test_jd_vacancies.db")
        if db_path.exists():
            db_path.unlink()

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
            listed = await list_jds(status="open", session=session)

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
            summary = await get_jd_vacancy_summary(session=session)

        self.assertEqual(summary.open_jds, 3)
        self.assertEqual(summary.jds_with_vacancy_count, 2)
        self.assertEqual(summary.jds_without_vacancy_count, 1)
        self.assertEqual(summary.total_vacancies, 6)

    def test_negative_vacancy_count_is_rejected(self):
        with self.assertRaises(ValidationError):
            JDCreateRequest(title="Bad", raw_text="Bad", vacancy_count=-1)

        with self.assertRaises(ValidationError):
            JDUpdateRequest(vacancy_count=-1)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_jd_vacancies
```

Expected: FAIL because schemas do not define `vacancy_count` and `get_jd_vacancy_summary` does not exist.

- [ ] **Step 3: Add schema fields and summary response**

In `backend/app/models/schemas.py`, keep the existing Pydantic import because it already includes `Field`:

```python
from pydantic import BaseModel, Field
```

Update `JDCreateRequest`:

```python
class JDCreateRequest(BaseModel):
    title: str
    raw_text: str
    department: str = ""
    location: str = ""
    vacancy_count: int | None = Field(default=None, ge=0)
```

Update `JDUpdateRequest`:

```python
class JDUpdateRequest(BaseModel):
    title: str | None = None
    raw_text: str | None = None
    department: str | None = None
    location: str | None = None
    vacancy_count: int | None = Field(default=None, ge=0)
```

Update `JDResponse`:

```python
class JDResponse(BaseModel):
    id: str
    title: str
    raw_text: str = ""
    department: str = ""
    location: str = ""
    vacancy_count: int | None = None
    status: str = "open"
    structured_data: ParsedJD | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
```

Add this after `JDResponse`:

```python
class JDVacancySummaryResponse(BaseModel):
    open_jds: int = 0
    jds_with_vacancy_count: int = 0
    jds_without_vacancy_count: int = 0
    total_vacancies: int = 0
```

- [ ] **Step 4: Run tests again to verify partial failure**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_jd_vacancies
```

Expected: FAIL because route code does not yet persist, return, or summarize `vacancy_count`.

- [ ] **Step 5: Leave the failing test in place for Task 3**

Do not commit yet. The tests intentionally remain red until Task 3 adds the route implementation, so the first implementation commit can stay green.

---

### Task 3: Backend Route Implementation

**Files:**
- Modify: `backend/app/api/routes/jds.py`
- Modify: `backend/tests/test_jd_vacancies.py`

- [ ] **Step 1: Update imports**

In `backend/app/api/routes/jds.py`, change:

```python
from sqlalchemy import delete as sa_delete, select
```

to:

```python
from sqlalchemy import case, delete as sa_delete, func, select
```

Change the schema import:

```python
from app.models.schemas import JDCreateRequest, JDResponse, JDUpdateRequest, ParsedJD
```

to:

```python
from app.models.schemas import (
    JDCreateRequest,
    JDResponse,
    JDUpdateRequest,
    JDVacancySummaryResponse,
    ParsedJD,
)
```

- [ ] **Step 2: Persist vacancy count on create**

In `create_jd`, add `vacancy_count=req.vacancy_count` to the `JobDescription(...)` constructor:

```python
    jd = JobDescription(
        title=req.title,
        raw_text=req.raw_text,
        structured_data=ParsedJD(title=req.title, department=req.department, location=req.location).model_dump(),
        department=req.department,
        location=req.location,
        vacancy_count=req.vacancy_count,
    )
```

Add `vacancy_count=jd.vacancy_count` to the returned `JDResponse`:

```python
        vacancy_count=jd.vacancy_count,
```

- [ ] **Step 3: Return vacancy count from list and detail**

In every `JDResponse(...)` inside `list_jds` and `get_jd`, add:

```python
            vacancy_count=jd.vacancy_count,
```

Place it near `location=jd.location`.

- [ ] **Step 4: Add the summary endpoint before `/{jd_id}`**

Add this route after `list_jds` and before `@router.get("/{jd_id}", response_model=JDResponse)`:

```python
@router.get("/vacancies/summary", response_model=JDVacancySummaryResponse)
async def get_jd_vacancy_summary(
    session: AsyncSession = Depends(get_session),
):
    """汇总开放职位的空缺数"""
    result = await session.execute(
        select(
            func.count(JobDescription.id),
            func.count(JobDescription.vacancy_count),
            func.coalesce(
                func.sum(
                    case(
                        (JobDescription.vacancy_count.is_(None), 1),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(func.sum(JobDescription.vacancy_count), 0),
        ).where(JobDescription.status == "open")
    )
    open_jds, with_count, without_count, total_vacancies = result.one()
    return JDVacancySummaryResponse(
        open_jds=int(open_jds or 0),
        jds_with_vacancy_count=int(with_count or 0),
        jds_without_vacancy_count=int(without_count or 0),
        total_vacancies=int(total_vacancies or 0),
    )
```

- [ ] **Step 5: Return vacancy count from update**

In the final `JDResponse(...)` inside `update_jd`, add:

```python
        vacancy_count=jd.vacancy_count,
```

The existing `updates = req.model_dump(exclude_unset=True)` and `setattr(jd, key, value)` loop will handle set, change, and explicit clear to `None`.

- [ ] **Step 6: Run JD vacancy tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_jd_vacancies
```

Expected: PASS.

- [ ] **Step 7: Run backend regression tests for nearby surfaces**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_jd_vacancies tests.test_sqlite_schema tests.test_app_smoke
```

Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add backend/app/api/routes/jds.py backend/app/models/schemas.py backend/tests/test_jd_vacancies.py
git commit -m "feat: expose jd vacancy summary api"
```

---

### Task 4: Frontend API Types and Create Modal

**Files:**
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/jds.ts`
- Modify: `frontend/src/pages/JDPage/JDCreateModal.tsx`
- Modify: `frontend/src/i18n/zh.json`
- Modify: `frontend/src/i18n/en.json`

- [ ] **Step 1: Update TypeScript API types**

In `frontend/src/api/types.ts`, add `vacancy_count` to `JDResponse` after `location`:

```ts
  vacancy_count: number | null;
```

Add this interface after `JDResponse`:

```ts
export interface JDVacancySummary {
  open_jds: number;
  jds_with_vacancy_count: number;
  jds_without_vacancy_count: number;
  total_vacancies: number;
}
```

- [ ] **Step 2: Update JD API client**

Replace `frontend/src/api/jds.ts` with:

```ts
import apiClient from "./client";
import type { JDResponse, JDVacancySummary } from "./types";

export function createJD(data: {
  title: string;
  raw_text: string;
  department: string;
  location: string;
  vacancy_count?: number | null;
}): Promise<JDResponse> {
  return apiClient.post<JDResponse>("/jds/create", data);
}

export function listJDs(status = "open"): Promise<JDResponse[]> {
  return apiClient.get<JDResponse[]>("/jds", { status });
}

export function getJD(id: string): Promise<JDResponse> {
  return apiClient.get<JDResponse>(`/jds/${id}`);
}

export function getJDVacancySummary(): Promise<JDVacancySummary> {
  return apiClient.get<JDVacancySummary>("/jds/vacancies/summary");
}

export function parseJDFile(file: File): Promise<{ text: string; filename: string }> {
  return apiClient.upload("/jds/parse-file", file);
}

export function updateJD(
  id: string,
  data: {
    title?: string;
    raw_text?: string;
    department?: string;
    location?: string;
    vacancy_count?: number | null;
  }
): Promise<JDResponse> {
  return apiClient.patch<JDResponse>(`/jds/${id}`, data);
}
```

- [ ] **Step 3: Add i18n strings for create form**

In `frontend/src/i18n/zh.json`, add these keys inside `"jd"` after `"location"`:

```json
    "vacancy_count": "空缺数",
    "vacancy_count_placeholder": "未设置",
```

In `frontend/src/i18n/en.json`, add these keys inside `"jd"` after `"location"`:

```json
    "vacancy_count": "Vacancy Count",
    "vacancy_count_placeholder": "Not set",
```

- [ ] **Step 4: Add create modal state and parser**

In `frontend/src/pages/JDPage/JDCreateModal.tsx`, add `NumberInput` to the Mantine import:

```ts
import { Modal, NumberInput, TextInput, Textarea, Stack, SegmentedControl, Text } from "@mantine/core";
```

Add this state after `location`:

```ts
  const [vacancyCount, setVacancyCount] = useState<number | "">("");
```

Add this helper before `handleSubmit`:

```ts
  const normalizedVacancyCount = vacancyCount === "" ? null : vacancyCount;
```

- [ ] **Step 5: Submit and reset vacancy count**

Change the create call inside `handleSubmit` to:

```ts
      await execute({
        title,
        department,
        location,
        raw_text: rawText,
        vacancy_count: normalizedVacancyCount,
      });
```

After each existing `setLocation("")` in `handleSubmit` and `handleClose`, add:

```ts
      setVacancyCount("");
```

- [ ] **Step 6: Render optional numeric input**

Add this `NumberInput` after the location `TextInput`:

```tsx
        <NumberInput
          label={t("jd.vacancy_count")}
          placeholder={t("jd.vacancy_count_placeholder")}
          value={vacancyCount}
          onChange={(value) => setVacancyCount(typeof value === "number" ? value : "")}
          min={0}
          allowDecimal={false}
        />
```

- [ ] **Step 7: Run frontend typecheck/build to verify**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/api/types.ts frontend/src/api/jds.ts frontend/src/pages/JDPage/JDCreateModal.tsx frontend/src/i18n/zh.json frontend/src/i18n/en.json
git commit -m "feat: add vacancy count to jd create flow"
```

---

### Task 5: JD Page List, Edit Flow, and Summary Modal

**Files:**
- Modify: `frontend/src/pages/JDPage/index.tsx`
- Modify: `frontend/src/i18n/zh.json`
- Modify: `frontend/src/i18n/en.json`

- [ ] **Step 1: Update imports**

In `frontend/src/pages/JDPage/index.tsx`, change the Mantine import to:

```ts
import { Badge, Modal, Text, Stack, Group, Paper, SimpleGrid, TextInput, Textarea, Button, NumberInput } from "@mantine/core";
```

Change the API import to:

```ts
import { listJDs, getJD, updateJD, getJDVacancySummary } from "../../api/jds";
```

Change the type import to:

```ts
import type { JDResponse, JDVacancySummary } from "../../api/types";
```

- [ ] **Step 2: Add state and summary loader**

Add these state values after `editLocation`:

```ts
  const [editVacancyCount, setEditVacancyCount] = useState<number | "">("");
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [vacancySummary, setVacancySummary] = useState<JDVacancySummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
```

Add this function before `openDetail`:

```ts
  const openVacancySummary = async () => {
    setSummaryLoading(true);
    try {
      const summary = await getJDVacancySummary();
      setVacancySummary(summary);
      setSummaryOpen(true);
    } catch {
      notifications.show({ message: t("common.error"), color: "red" });
    } finally {
      setSummaryLoading(false);
    }
  };
```

- [ ] **Step 3: Load and save edit vacancy count**

In `startEditing`, after `setEditLocation(detail.location);`, add:

```ts
    setEditVacancyCount(detail.vacancy_count ?? "");
```

In `handleSaveEdit`, add `vacancy_count` to the update payload:

```ts
        vacancy_count: editVacancyCount === "" ? null : editVacancyCount,
```

- [ ] **Step 4: Add the table column**

Add this column after `location`:

```tsx
    {
      key: "vacancy_count",
      header: t("jd.vacancy_count"),
      render: (row) => (
        <Text size="md">
          {row.vacancy_count == null ? t("jd.vacancy_count_placeholder") : row.vacancy_count}
        </Text>
      ),
    },
```

- [ ] **Step 5: Add the header action**

Replace the `actions` prop on `PageHeader` with:

```tsx
        actions={
          <Group gap="sm">
            <Button variant="outline" color="cyan" onClick={openVacancySummary} loading={summaryLoading}>
              {t("jd.query_vacancies")}
            </Button>
            <GradientButton onClick={() => setCreateOpen(true)}>{t("jd.create")}</GradientButton>
          </Group>
        }
```

- [ ] **Step 6: Show vacancy count in detail header**

Inside the detail `Stack` under department/location, add:

```tsx
                  <Text c="dimmed" size="sm">
                    {t("jd.vacancy_count")}:{" "}
                    {detail.vacancy_count == null ? t("jd.vacancy_count_placeholder") : detail.vacancy_count}
                  </Text>
```

- [ ] **Step 7: Add edit numeric input**

Add this `NumberInput` after the location `TextInput` in the editing form:

```tsx
            <NumberInput
              label={t("jd.vacancy_count")}
              placeholder={t("jd.vacancy_count_placeholder")}
              value={editVacancyCount}
              onChange={(value) => setEditVacancyCount(typeof value === "number" ? value : "")}
              min={0}
              allowDecimal={false}
            />
```

- [ ] **Step 8: Add the summary modal**

Add this modal before the existing detail modal:

```tsx
      <Modal
        opened={summaryOpen}
        onClose={() => setSummaryOpen(false)}
        title={t("jd.vacancy_summary")}
        size="md"
      >
        {vacancySummary && (
          <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.open_jds")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.open_jds}</Text>
            </Paper>
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.total_vacancies")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.total_vacancies}</Text>
            </Paper>
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.jds_with_vacancy_count")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.jds_with_vacancy_count}</Text>
            </Paper>
            <Paper withBorder radius="lg" p="md">
              <Text size="sm" c="dimmed" fw={700}>{t("jd.jds_without_vacancy_count")}</Text>
              <Text size="xl" fw={800}>{vacancySummary.jds_without_vacancy_count}</Text>
            </Paper>
          </SimpleGrid>
        )}
      </Modal>
```

- [ ] **Step 9: Add remaining i18n strings**

In `frontend/src/i18n/zh.json`, add these keys inside `"jd"`:

```json
    "query_vacancies": "查询空缺",
    "vacancy_summary": "空缺汇总",
    "open_jds": "开放职位",
    "total_vacancies": "总空缺数",
    "jds_with_vacancy_count": "已设置空缺职位",
    "jds_without_vacancy_count": "未设置空缺职位",
```

In `frontend/src/i18n/en.json`, add these keys inside `"jd"`:

```json
    "query_vacancies": "Query Vacancies",
    "vacancy_summary": "Vacancy Summary",
    "open_jds": "Open JDs",
    "total_vacancies": "Total Vacancies",
    "jds_with_vacancy_count": "JDs With Vacancy Count",
    "jds_without_vacancy_count": "JDs Without Vacancy Count",
```

- [ ] **Step 10: Run frontend build**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

- [ ] **Step 11: Commit**

```bash
git add frontend/src/pages/JDPage/index.tsx frontend/src/i18n/zh.json frontend/src/i18n/en.json
git commit -m "feat: show jd vacancy summary"
```

---

### Task 6: End-to-End Verification

**Files:**
- No code changes expected unless verification finds a defect.

- [ ] **Step 1: Run focused backend tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_jd_vacancies tests.test_sqlite_schema tests.test_app_smoke
```

Expected: PASS.

- [ ] **Step 2: Run frontend build**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

- [ ] **Step 3: Check git status for intentional changes only**

Run:

```bash
git status --short
```

Expected: only intended implementation files are modified or the working tree is clean after commits. Existing unrelated local changes such as `.claude/worktrees/*`, `backend/data/*.db`, and `.superpowers/` should not be reverted or included unless the user explicitly asks.

- [ ] **Step 4: Optional manual smoke check**

If the local dev stack is already running, visit `/jds`, create a JD with an empty vacancy count, edit it to a positive integer, and click "Query Vacancies". Expected: the table changes from "Not set" to the number, and the summary modal total includes that number.

- [ ] **Step 5: Final implementation commit if needed**

If verification required small fixes after the previous commits, commit them:

```bash
git add backend frontend
git commit -m "fix: polish jd vacancy count flow"
```
