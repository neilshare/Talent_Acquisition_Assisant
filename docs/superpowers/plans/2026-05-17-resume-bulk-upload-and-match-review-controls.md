# Resume Bulk Upload And Match Review Controls Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix batch resume upload reliability and change talent matching so only pending-review resumes are evaluated, while user-selected hired resumes act as positive samples and rejected resumes act as negative samples.

**Architecture:** Keep the existing resume status enum (`candidate`, `hired`, `rejected`) to avoid an unnecessary migration, but treat `candidate` as the UI/business meaning of "待评审". Replace the frontend's many-parallel single-file upload behavior with an explicit bulk-upload API that accepts multiple files and returns per-file results, then extend the match request/response contract so the match page can send candidate-scope controls plus explicit positive and negative benchmark resume IDs.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy async, SQLite, Pydantic v2, React 18, TypeScript, Vite, Mantine v7, i18next.

---

## Requirement Summary

- 批量上传简历当前会失败，需要先补齐可复现、可观测、可部分成功返回的上传链路。
- 人才匹配时，只评判“待评审”简历，不把“已入职/已淘汰”再混入候选池。
- 匹配时允许输入“已入职”简历作为正样本、“已淘汰”简历作为负样本。
- 这次先把需求写进设计规划，后续按规划实施。

## Current-State Notes

- `frontend/src/pages/ResumePage/index.tsx` currently uploads all selected files by firing `uploadResume(file)` for every file in parallel via `Promise.allSettled(...)`.
- `frontend/src/api/resumes.ts` and `frontend/src/api/client.ts` only support a single-file upload API.
- `backend/app/api/routes/resumes.py` only exposes `POST /api/resumes/upload` for one file at a time.
- Resume status is already persisted as `candidate | hired | rejected` in `backend/app/models/db.py`; changing matching scope can reuse this directly.
- `backend/app/api/routes/matches.py` currently retrieves candidates from the whole resume corpus and auto-loads positive/negative benchmarks from historical outcome search, with no request-time controls from the UI.
- `frontend/src/pages/MatchPage/index.tsx` currently only sends `jd_id`.

## Product Decisions

- Do not add a new database enum value for “待评审”; map UI label “待评审” to backend status `candidate`.
- Do not remove the existing single-file upload API; keep it for compatibility and add a dedicated bulk endpoint.
- Bulk upload should support partial success: one bad file must not cause the whole batch to fail.
- Positive and negative samples are explicit user selections on the match page, not inferred silently from all hired/rejected resumes in the system.
- If the user does not select manual samples, keep the existing automatic historical benchmark retrieval as fallback behavior.

## File Structure

- Modify `backend/app/models/schemas.py`: add bulk upload request/response models and richer match request/response fields.
- Modify `backend/app/api/routes/resumes.py`: add `POST /bulk-upload`, refactor single-file ingest into reusable helper(s), and return per-file results.
- Modify `backend/app/api/routes/matches.py`: restrict candidate pool to pending-review resumes and support manual positive/negative sample IDs.
- Modify `backend/app/services/search.py`: add resume-status filtering to candidate retrieval and helper queries for selected benchmark resumes if needed.
- Create `backend/tests/test_resume_bulk_upload.py`: backend tests for per-file success/failure, duplicate handling, and partial success behavior.
- Create `backend/tests/test_match_review_controls.py`: backend tests for pending-only candidate scope, sample validation, and fallback behavior.
- Modify `frontend/src/api/types.ts`: add bulk upload result types and richer match request/response types.
- Modify `frontend/src/api/client.ts`: add multi-file form-data upload helper.
- Modify `frontend/src/api/resumes.ts`: add `bulkUploadResumes(files)` API.
- Modify `frontend/src/api/matches.ts`: send the expanded match request payload.
- Modify `frontend/src/pages/ResumePage/index.tsx`: switch bulk upload UI to the new endpoint and surface per-file results.
- Modify `frontend/src/pages/MatchPage/index.tsx`: add pending-review scope copy plus positive/negative sample selectors.
- Modify `frontend/src/i18n/zh.json` and `frontend/src/i18n/en.json`: add labels/messages for new upload and match controls.
- Optionally modify `docs/TEST_REPORT.md`: append verification results after implementation.

---

### Task 1: Reproduce And Pin Down The Batch Upload Failure

**Files:**
- Create: `backend/tests/test_resume_bulk_upload.py`
- Modify: `frontend/src/pages/ResumePage/index.tsx`
- Modify: `frontend/src/api/resumes.ts`

- [ ] **Step 1: Write failing backend tests for bulk-upload behavior**

Create `backend/tests/test_resume_bulk_upload.py` with coverage for:

```python
import io
import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///data/test_resume_bulk_upload.db"

from fastapi import BackgroundTasks, HTTPException, UploadFile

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
            await bulk_upload_resumes(BackgroundTasks(), files=first, session=session, _=True)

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
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_resume_bulk_upload -v
```

Expected: FAIL because `bulk_upload_resumes` and its response contract do not exist yet.

- [ ] **Step 3: Confirm the current frontend failure mode before changing behavior**

Document the current client behavior in `frontend/src/pages/ResumePage/index.tsx` by noting the existing pattern:

```ts
const tasks = Array.from(files).map(async (file) => {
  await uploadResume(file);
});
const results = await Promise.allSettled(tasks);
```

Expected diagnosis to capture in code review / implementation notes:

- parallel fan-out makes one batch appear flaky under auth, duplicate, timeout, or parser variance;
- the UI only returns aggregate success/fail counts, not per-file causes;
- there is no backend batch transaction boundary or per-batch response model.

- [ ] **Step 4: Commit**

```bash
git add backend/tests/test_resume_bulk_upload.py
git commit -m "test: reproduce resume bulk upload failures"
```

---

### Task 2: Add A Dedicated Bulk Upload API With Partial Success

**Files:**
- Modify: `backend/app/models/schemas.py`
- Modify: `backend/app/api/routes/resumes.py`

- [ ] **Step 1: Add bulk-upload response models**

In `backend/app/models/schemas.py`, add:

```python
class ResumeBulkUploadItem(BaseModel):
    filename: str
    ok: bool
    resume_id: str | None = None
    error_message: str | None = None


class ResumeBulkUploadResponse(BaseModel):
    total: int
    succeeded: int
    failed: int
    results: list[ResumeBulkUploadItem] = Field(default_factory=list)
```

- [ ] **Step 2: Extract single-file ingest into a reusable helper**

Refactor `backend/app/api/routes/resumes.py` so the core single-file path becomes a helper with a shape like:

```python
async def _store_uploaded_resume(
    session: AsyncSession,
    background_tasks: BackgroundTasks,
    file: UploadFile,
) -> ResumeUploadResponse:
    ...
```

The existing `upload_resume(...)` endpoint should become a thin wrapper around this helper.

- [ ] **Step 3: Add the new bulk endpoint**

Add a new endpoint in `backend/app/api/routes/resumes.py`:

```python
@router.post("/bulk-upload", response_model=ResumeBulkUploadResponse)
async def bulk_upload_resumes(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    session: AsyncSession = Depends(get_session),
    _: bool = Depends(require_auth),
):
    ...
```

Behavior requirements:

- iterate files sequentially inside the request, not with `asyncio.gather`;
- each file reuses the shared helper logic;
- duplicate / unsupported / parsing failures are captured per file as `ok=False`;
- successful files still commit and enqueue background ingest;
- the endpoint returns HTTP 200 with per-file results when at least the request itself is valid.

- [ ] **Step 4: Handle session safety for per-file failures**

Use one of these patterns consistently:

```python
try:
    result = await _store_uploaded_resume(...)
except HTTPException as exc:
    await session.rollback()
    ...
except SQLAlchemyError:
    await session.rollback()
    ...
```

Important design rule: after a failed file, the session must be clean before the next file is processed.

- [ ] **Step 5: Run the bulk-upload tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_resume_bulk_upload -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/models/schemas.py backend/app/api/routes/resumes.py backend/tests/test_resume_bulk_upload.py
git commit -m "feat: add bulk resume upload api"
```

---

### Task 3: Switch The Frontend To The Bulk Upload Contract

**Files:**
- Modify: `frontend/src/api/client.ts`
- Modify: `frontend/src/api/resumes.ts`
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/pages/ResumePage/index.tsx`
- Modify: `frontend/src/i18n/zh.json`
- Modify: `frontend/src/i18n/en.json`

- [ ] **Step 1: Add frontend types**

In `frontend/src/api/types.ts`, add:

```ts
export interface ResumeBulkUploadItem {
  filename: string;
  ok: boolean;
  resume_id?: string | null;
  error_message?: string | null;
}

export interface ResumeBulkUploadResponse {
  total: number;
  succeeded: number;
  failed: number;
  results: ResumeBulkUploadItem[];
}
```

- [ ] **Step 2: Add multi-file upload helper**

In `frontend/src/api/client.ts`, add:

```ts
  uploadMany<T>(path: string, files: File[]): Promise<T> {
    const form = new FormData();
    files.forEach((file) => form.append("files", file));
    return fetch(buildUrl(path), {
      method: "POST",
      headers: { ...authHeaders() },
      body: form,
    }).then(async (resp) => {
      if (!resp.ok) {
        const body = await resp.text();
        throw new Error(body || `${resp.status} ${resp.statusText}`);
      }
      return resp.json();
    });
  },
```

- [ ] **Step 3: Add bulk upload API wrapper**

In `frontend/src/api/resumes.ts`, add:

```ts
export function bulkUploadResumes(files: File[]): Promise<ResumeBulkUploadResponse> {
  return apiClient.uploadMany<ResumeBulkUploadResponse>("/resumes/bulk-upload", files);
}
```

- [ ] **Step 4: Replace parallel single-file fan-out in `ResumePage`**

Replace the current `Promise.allSettled(...)` block in `frontend/src/pages/ResumePage/index.tsx` with one request:

```ts
const fileList = Array.from(files);
setUploading(true);
setUploadProgress({ current: 0, total: fileList.length });

try {
  const result = await bulkUploadResumes(fileList);
  setUploadProgress({ current: result.total, total: result.total });
  notifications.show({
    message: t("resume.upload_result", {
      success: result.succeeded,
      fail: result.failed,
    }),
    color: result.failed > 0 ? "orange" : "cyan",
  });
} catch (error) {
  notifications.show({ message: t("common.error"), color: "red" });
} finally {
  setUploading(false);
  setUploadProgress({ current: 0, total: 0 });
  if (fileInputRef.current) fileInputRef.current.value = "";
  refresh();
}
```

Optional but recommended UI addition inside the page:

- show the last failed filenames with server error messages in a small `Alert` or modal;
- keep the current aggregate progress bar for user feedback.

- [ ] **Step 5: Update copy**

Add translations for:

- “待评审”
- “正样本”
- “负样本”
- “部分上传成功”
- “查看失败明细”

- [ ] **Step 6: Run frontend verification**

Run:

```bash
npm run build
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/client.ts frontend/src/api/resumes.ts frontend/src/api/types.ts frontend/src/pages/ResumePage/index.tsx frontend/src/i18n/zh.json frontend/src/i18n/en.json
git commit -m "feat: use bulk resume upload flow in ui"
```

---

### Task 4: Restrict Matching To Pending-Review Resumes

**Files:**
- Modify: `backend/app/models/schemas.py`
- Modify: `backend/app/services/search.py`
- Modify: `backend/app/api/routes/matches.py`
- Create: `backend/tests/test_match_review_controls.py`

- [ ] **Step 1: Write failing tests for pending-only scope**

Create `backend/tests/test_match_review_controls.py` with a test like:

```python
async def test_match_only_ranks_candidate_status_resumes(self):
    # seed 1 candidate, 1 hired, 1 rejected with searchable chunks
    # run match with jd_id only
    # assert ranked results only include the candidate resume_id
```

Also add:

```python
async def test_manual_positive_and_negative_samples_override_auto_benchmarks(self):
    # seed hired/rejected resumes and pass explicit IDs in MatchRequest
    # assert response benchmark counts reflect those chosen resumes
```

- [ ] **Step 2: Expand `MatchRequest`**

In `backend/app/models/schemas.py`, change:

```python
class MatchRequest(BaseModel):
    jd_id: str
    candidate_statuses: list[Literal["candidate"]] = Field(default_factory=lambda: ["candidate"])
    positive_resume_ids: list[str] = Field(default_factory=list)
    negative_resume_ids: list[str] = Field(default_factory=list)
```

Design note: `candidate_statuses` is intentionally constrained to `"candidate"` for now so the API reflects the product rule instead of pretending more modes are supported.

- [ ] **Step 3: Add candidate-status filtering to search**

Update `backend/app/services/search.py` so `search_candidates(...)` accepts a status filter:

```python
    async def search_candidates(
        self,
        session: AsyncSession,
        jd_embedding: list[float],
        jd_text: str = "",
        top_k: int = None,
        resume_statuses: list[str] | None = None,
    ) -> list[dict]:
```

Implementation rule:

- join `resume_chunks` back to `resumes`;
- apply `Resume.status IN (...)`;
- default to `["candidate"]` when no explicit list is supplied by the route.

- [ ] **Step 4: Use the filter in `run_match`**

In `backend/app/api/routes/matches.py`, change:

```python
candidates = await search_svc.search_candidates(session, jd_embedding, jd_query_text)
```

to:

```python
candidates = await search_svc.search_candidates(
    session,
    jd_embedding,
    jd_query_text,
    resume_statuses=req.candidate_statuses or ["candidate"],
)
```

- [ ] **Step 5: Run backend tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_match_review_controls -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/models/schemas.py backend/app/services/search.py backend/app/api/routes/matches.py backend/tests/test_match_review_controls.py
git commit -m "feat: restrict match candidates to pending review"
```

---

### Task 5: Support Manual Positive/Negative Sample Selection In Matching

**Files:**
- Modify: `backend/app/api/routes/matches.py`
- Modify: `backend/app/models/schemas.py`
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/matches.ts`
- Modify: `frontend/src/pages/MatchPage/index.tsx`

- [ ] **Step 1: Add backend validation for manual sample IDs**

In `backend/app/api/routes/matches.py`, add a helper:

```python
async def _load_manual_benchmarks(
    session: AsyncSession,
    resume_ids: list[str],
    expected_status: str,
    label: str,
) -> list[dict]:
    ...
```

Validation rules:

- every positive sample resume must exist and have `Resume.status == "hired"`;
- every negative sample resume must exist and have `Resume.status == "rejected"`;
- invalid IDs should return 422 with a clear message;
- duplicates across positive and negative lists should return 422.

- [ ] **Step 2: Wire manual samples into the ranking path**

In `run_match(...)`, replace the current unconditional auto-benchmark lookup:

```python
positive_benchmarks = await search_svc.search_outcome_benchmarks(...)
negative_benchmarks = await search_svc.search_outcome_benchmarks(...)
```

with:

```python
if req.positive_resume_ids:
    positive_benchmarks = await _load_manual_benchmarks(session, req.positive_resume_ids, "hired", "positive")
else:
    positive_benchmarks = await search_svc.search_outcome_benchmarks(session, jd_embedding, ["hired"])

if req.negative_resume_ids:
    negative_benchmarks = await _load_manual_benchmarks(session, req.negative_resume_ids, "rejected", "negative")
else:
    negative_benchmarks = await search_svc.search_outcome_benchmarks(session, jd_embedding, ["rejected"])
```

Each manual benchmark dict must still contain the fields expected by `_build_benchmark_payload(...)`:

```python
{
    "resume_id": str(resume.id),
    "jd_id": "",
    "jd_title": "",
    "outcome": "hired" or "rejected",
    "reason": "manual sample",
    "decision_notes": "",
    "structured_data": resume.structured_data or {},
    "similarity": 1.0,
}
```

- [ ] **Step 3: Expand frontend request typing**

In `frontend/src/api/types.ts`, add:

```ts
export interface MatchRunRequest {
  jd_id: string;
  candidate_statuses?: "candidate"[];
  positive_resume_ids?: string[];
  negative_resume_ids?: string[];
}
```

Update `frontend/src/api/matches.ts`:

```ts
export function runMatch(request: MatchRunRequest): Promise<MatchResponse> {
  return apiClient.post<MatchResponse>("/match", request);
}
```

- [ ] **Step 4: Add match-page controls**

In `frontend/src/pages/MatchPage/index.tsx`:

- load candidate resumes with `listResumes("candidate")`;
- load hired resumes with `listResumes("hired")`;
- load rejected resumes with `listResumes("rejected")`;
- keep JD selector as-is;
- add one read-only hint that the evaluated pool is “待评审简历”;
- add two multi-select controls:

```ts
positiveResumeIds: string[]
negativeResumeIds: string[]
```

Submit:

```ts
await match({
  jd_id: selectedJdId,
  candidate_statuses: ["candidate"],
  positive_resume_ids: positiveResumeIds,
  negative_resume_ids: negativeResumeIds,
});
```

UI rule:

- positive selector only shows hired resumes;
- negative selector only shows rejected resumes;
- already selected positive IDs cannot be selected again as negative IDs.

- [ ] **Step 5: Run frontend verification**

Run:

```bash
npm run build
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/routes/matches.py backend/app/models/schemas.py frontend/src/api/types.ts frontend/src/api/matches.ts frontend/src/pages/MatchPage/index.tsx
git commit -m "feat: add manual match benchmark controls"
```

---

### Task 6: End-To-End Verification

**Files:**
- Modify: `docs/TEST_REPORT.md` (optional)

- [ ] **Step 1: Run backend tests**

Run:

```bash
cd backend && venv/bin/python -m unittest tests.test_resume_bulk_upload tests.test_match_review_controls -v
```

Expected: PASS.

- [ ] **Step 2: Run frontend build**

Run:

```bash
npm run build
```

Expected: PASS.

- [ ] **Step 3: Run the local app and smoke the two flows**

Run:

```bash
make dev-backend
make dev-frontend
```

Manual smoke checklist:

- batch upload 3 files where 1 is invalid -> page shows 2 success / 1 failure;
- uploaded successful files appear in the “待评审” tab;
- match page only evaluates pending-review resumes;
- selected hired resumes are shown as positive samples in the response counts;
- selected rejected resumes are shown as negative samples in the response counts.

- [ ] **Step 4: Record verification notes**

Append concise results to `docs/TEST_REPORT.md`, including:

- commands run;
- whether partial-success upload worked;
- whether manual positive/negative samples changed benchmark counts;
- any residual UX issues.

- [ ] **Step 5: Commit**

```bash
git add docs/TEST_REPORT.md
git commit -m "test: verify bulk upload and match review controls"
```

---

## Risks And Open Questions

- The current upload progress bar is request-count based, not server-side per-file stream progress; this plan keeps that lightweight behavior.
- `listResumes(status)` currently returns only one status at a time. That is acceptable for the match-page selectors, but if selector performance becomes poor, a batch list API may be worth adding later.
- Manual positive/negative sample selection changes ranking context; if the product later wants “manual samples + auto similar-history samples together”, that should be a separate requirement.
- If the user eventually wants the database status string itself to become `pending_review`, that would require a migration and broader API/UI churn. This plan intentionally avoids that for now.

## Self-Review

- Spec coverage: includes batch upload failure handling, pending-only evaluation, positive sample input, negative sample input, and repo-local planning output.
- Placeholder scan: no `TODO` / `TBD` placeholders remain; each task names files and checks.
- Type consistency: this plan consistently treats backend pending-review status as `candidate` and manual sample inputs as `positive_resume_ids` / `negative_resume_ids`.

Plan complete and saved to `docs/superpowers/plans/2026-05-17-resume-bulk-upload-and-match-review-controls.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**
