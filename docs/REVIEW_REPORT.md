# Agent_TA Code Review Report

Review date: 2026-05-14  
Scope: `backend/app`, `frontend/src`, Alembic/DB config, frontend/backend API contract, LLM/RAG path.

## Executive Summary

The previously reported blocking issues have largely been addressed. The current code has:

- Real Alembic initial schema migration.
- Frontend API auth headers and query serialization.
- `/api/stats` and `GET /api/match` implemented.
- Mutating/expensive routes protected by `require_auth`.
- ORM metadata aligned with migration check/unique constraints.
- Duplicate resume and duplicate historical hire conflicts handled as 409.
- Match list/detail benchmark title behavior aligned.
- LLM/BGE/RAG path improved with config-driven BGE, raw-text resume chunks, RRF retrieval, LLM top-k limiting, and output repair.

Current status: frontend build and backend syntax checks pass. However, against the clarified product goal, the project is only partially aligned.

Clarified product goal: use existing resumes, JD records, and historical `HIRED` / `REJECTED` outcomes to judge whether a new candidate is qualified.

The current implementation can parse JD/resume data, retrieve similar candidates, retrieve historical successful hires, and ask the LLM to rank candidates. It does not yet fully implement the clarified goal because rejected examples are not modeled as JD-specific historical outcomes and are not used as negative benchmarks in retrieval or LLM reasoning.

Update after implementation: the main product gap has been addressed in code. The system now has a JD-specific `candidate_outcomes` model, positive/negative benchmark retrieval, deterministic must-have gates, explicit LLM qualification decisions, and frontend UI for recording JD-level decisions. Runtime database migration and live LLM/BGE execution still need integration verification.

## Verification

| Area | Command / Check | Result |
| --- | --- | --- |
| Backend syntax | `python -m compileall -q backend\app` | Passed |
| Alembic syntax | `python -m compileall -q backend\alembic` | Passed |
| Frontend build/typecheck | `npm run build` | Passed |
| Frontend audit | `npm audit --audit-level=moderate` | Passed, 0 vulnerabilities |
| Schema import check | Imported `CandidateMatchInfo` and `CandidateOutcomeCreate` fields | Passed |
| Static wiring check | `rg` for outcome/prompt/match/frontend fields | Passed |
| FastAPI app import | `from app.main import app` | Blocked by local Python env missing `sqlalchemy` |
| Docker/Postgres integration | Not run | Docker/Postgres not verified in this environment |
| Live DeepSeek/BGE execution | Not run | API key/model runtime not verified |

Frontend build warning remains: the main JS chunk is larger than 500 kB after minification.

## Product Goal Review

### Goal Fit

The project now implements a RAG-assisted candidate qualification workflow using both positive and negative historical decisions.

What is currently supported:

- JD and resume structured extraction.
- Resume/JD chunking and BGE embedding generation.
- Candidate retrieval through vector search plus lexical full-text search.
- Historical benchmark retrieval from `HIRED` examples.
- Historical benchmark retrieval from `REJECTED` examples.
- LLM-based candidate ranking with explicit qualification decision output.
- Deterministic must-have gates for obvious hard requirement misses.
- Match result persistence and history retrieval.

What is missing for the clarified goal:

- No calibrated qualification threshold based on historical decisions.
- No backtesting on held-out historical `HIRED` / `REJECTED` cases.

Assessment: materially improved. The system now supports the core data and reasoning path for `HIRED` / `REJECTED`-based qualification. The remaining limitation is confidence validation: thresholds and accuracy still need to be proven with backtesting and clean DB/LLM integration tests.

### Data Model Gap

`Resume.status` still supports `candidate`, `hired`, and `rejected` as a global display status.

The new `candidate_outcomes` table links `jd_id`, `resume_id`, and `outcome`, so the system can now represent both positive and negative JD-specific decisions. `historical_hires` is retained as a compatibility path and now writes a corresponding hired outcome.

Recommended model direction:

- `backend/app/models/db.py` adds `CandidateOutcome`.
- `backend/alembic/versions/0002_candidate_outcomes.py` creates and backfills `candidate_outcomes`.
- `backend/app/api/routes/outcomes.py` exposes create/list/update/delete APIs.
- `backend/app/api/routes/historical.py` writes a `hired` candidate outcome for compatibility.

## LLM Prompt Review

The extraction prompts remain reasonable for structuring resumes and JDs. The match-ranking prompt has been updated to reason over JD requirements, similar `HIRED` examples, similar `REJECTED` examples, and deterministic gate results.

Current strengths:

- Uses JD requirements, historical successful hires, and historical rejected candidates as context.
- Requests evidence, matched skills, missing skills, strengths, and gaps.
- Requests explicit `decision`, `decision_confidence`, `must_have_pass`, `deal_breakers`, positive patterns, negative patterns, and risk flags.
- Includes fairness guidance and avoids protected demographic attributes.
- Includes prompt-injection resistance by treating candidate/JD content as untrusted data.

Current limitations:

- It does not calibrate candidate scores against historical accepted/rejected boundaries.
- It still depends on the LLM following the requested JSON contract; this needs prompt snapshot tests and mocked LLM tests.

Implemented prompt output changes:

- Added `decision`: `qualified`, `borderline`, or `not_qualified`.
- Added `decision_confidence`.
- Added `must_have_pass`.
- Added `deal_breakers`.
- Added `similar_hired_patterns`.
- Added `similar_rejected_patterns`.
- Added `risk_flags`.
- Kept `benchmark_comparison` as the grounded decision explanation field.

Implemented prompt logic changes:

- Applies JD must-have requirements before final scoring.
- Caps scores when hard requirements are missing.
- Compares each candidate against both similar hired and similar rejected historical examples.
- Separates "skill similarity" from "qualification decision."
- Requires evidence from resume/JD text for every major decision.

## Current Findings

### Medium

1. Docker/Postgres/pgvector integration has not been verified.
   - Evidence: only static inspection and local build/compile checks were run.
   - Impact: migration execution, extension availability, vector indexes, DB connectivity, and end-to-end API behavior may still fail in a clean environment.
   - Recommendation: run a clean integration pass: `docker compose up`, `alembic upgrade head`, `/api/health`, create JD, upload resume, run match, fetch match history.

2. `/api/health/ready` always reports ready.
   - Evidence: `backend/app/main.py` sets `ready = embedding_loaded or True`.
   - Impact: readiness does not actually prove BGE model availability or external dependency readiness.
   - Recommendation: either rename it to a lightweight health endpoint or make readiness check configurable and genuinely verify required dependencies.

3. Chinese lexical search remains weak.
   - Evidence: full-text search still uses Postgres `simple` config with `to_tsvector` / `plainto_tsquery`.
   - Impact: BM25 contribution for Chinese JD/resume text may be low; dense BGE retrieval likely carries most Chinese matching quality.
   - Recommendation: accept vector-heavy retrieval explicitly, or add skill-token/trigram/Chinese tokenizer support.

4. Frontend bearer token storage is suitable only for local/internal use.
   - Evidence: `frontend/src/api/client.ts` reads `agent-ta-auth-key` from `localStorage`.
   - Impact: vulnerable to token theft if XSS exists; not ideal for production.
   - Recommendation: keep documented as dev/internal, or replace with proper session/OAuth/httpOnly-cookie auth for production.

5. Large frontend bundle warning remains.
   - Evidence: Vite reports JS chunk over 500 kB after minification.
   - Impact: initial load may be heavier than necessary.
   - Recommendation: consider route-level dynamic imports or manual chunks after functional stabilization.

### Low

6. Generated artifacts/dependencies exist in the workspace.
   - Evidence: `frontend/node_modules` and `frontend/dist` are present locally.
   - Impact: if committed, repo size and review noise increase.
   - Recommendation: ensure `.gitignore` excludes generated artifacts and dependency folders.

7. Some terminal output still shows mojibake for Chinese comments/strings.
   - Impact: maintainability and prompt auditability can suffer in some shells/editors.
   - Recommendation: normalize UTF-8 handling and add prompt snapshot tests.

## Resolved From Previous Review

- Missing `/api/stats`: resolved.
- Missing `GET /api/match`: resolved.
- `POST /api/match` missing `settings` import: resolved.
- `_build_jd_query_text` education serialization `TypeError` risk: resolved.
- ORM/migration constraint drift for key status/unique constraints: resolved.
- Duplicate historical hire conflict returning 500: resolved.
- Match list/detail benchmark title inconsistency: resolved.
- Stats slash redirect reliance: resolved.
- Match history N+1 lookup for benchmark/JD titles: improved with batch loading.
- Embedding dimension mismatch only logging: resolved by raising `ValueError`.
- LLM ranking cleanup dropping omitted candidates: improved by appending fallback candidates.
- JD-specific `HIRED` / `REJECTED` outcome model: implemented with `candidate_outcomes`.
- Rejected historical samples unused by matching: resolved by `search_outcome_benchmarks`.
- Match output ranking without qualification decision: resolved with `decision`, `decision_confidence`, and `must_have_pass`.
- LLM prompt only comparing successful hires: resolved by explicit positive/negative benchmark sections.
- Frontend missing JD-level decision recording: resolved with Resume detail outcome form.

## Recommended Next Steps

1. Run Docker/Postgres integration from a clean database and apply `0002_candidate_outcomes`.
2. Run live match with real BGE and DeepSeek against seeded `HIRED` / `REJECTED` examples.
3. Add held-out backtesting: hide known historical outcomes, run matching, and compare predictions with actual labels.
4. Add backend integration tests for JD creation, resume upload, candidate outcomes, matching, and match history.
5. Add unit tests for qualification gates, LLM JSON repair, `_build_jd_query_text`, prompt formatting, and chunk builders.
6. Decide whether `/api/health/ready` should be shallow health or true dependency readiness.
