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

## Verification

| Area | Command / Check | Result |
| --- | --- | --- |
| Backend syntax | `python -m compileall -q backend\app` | Passed |
| Frontend build/typecheck | `npm run build` | Passed |
| Frontend audit | `npm audit --audit-level=moderate` | Passed, 0 vulnerabilities |
| Static import check | `matches.py` settings import and ORM constraints checked by AST | Passed |
| Alembic migration | `backend/alembic/versions/0001_initial_schema.py` inspected | Completed |
| Docker/Postgres integration | Not run | Docker/Postgres not verified in this environment |
| Live DeepSeek/BGE execution | Not run | API key/model runtime not verified |

Frontend build warning remains: the main JS chunk is larger than 500 kB after minification.

## Product Goal Review

### Goal Fit

The project currently implements a RAG-assisted candidate ranking workflow, not a complete historical `HIRED` / `REJECTED` qualification decision system.

What is currently supported:

- JD and resume structured extraction.
- Resume/JD chunking and BGE embedding generation.
- Candidate retrieval through vector search plus lexical full-text search.
- Historical benchmark retrieval from successful hires.
- LLM-based candidate ranking with evidence-oriented output.
- Match result persistence and history retrieval.

What is missing for the clarified goal:

- No JD-specific rejected outcome model.
- No unified historical outcome table linking `jd_id`, `resume_id`, and `outcome`.
- Rejected resumes are not retrieved as negative examples.
- The LLM prompt compares candidates against successful hires, but not against rejected candidates.
- No calibrated qualification threshold based on historical decisions.
- No backtesting on held-out historical `HIRED` / `REJECTED` cases.
- No explicit final decision schema such as `qualified`, `borderline`, or `not_qualified`.

Assessment: partially achieved. The system can help rank and explain candidates, but it cannot yet reliably claim to decide whether candidates are qualified based on both historical hires and rejections.

### Data Model Gap

`Resume.status` supports `candidate`, `hired`, and `rejected`, but this is a global resume status. It does not answer which JD a resume was hired or rejected for.

`historical_hires` stores positive examples only. There is no equivalent negative-example table or generalized outcome table. As a result, the system can learn from "who was hired" but not from "who was rejected for this JD and why."

Recommended model direction:

- Add a generalized `candidate_outcomes` or `application_outcomes` table.
- Required fields: `jd_id`, `resume_id`, `outcome`, `reason`, `decision_date`.
- Suggested `outcome` values: `hired`, `rejected`, `shortlisted`, `interviewed`, `withdrawn`.
- Add uniqueness constraint on `jd_id + resume_id` for final decisions where appropriate.
- Preserve `historical_hires` only if it remains useful as a compatibility view or specialized positive-outcome helper.

## LLM Prompt Review

The extraction prompts are generally reasonable for structuring resumes and JDs. The match-ranking prompt is reasonable for ranking candidates against a JD and successful historical hires, but it is not yet sufficient for the clarified business goal.

Current strengths:

- Uses JD requirements and historical successful hires as context.
- Requests evidence, matched skills, missing skills, strengths, and gaps.
- Includes fairness guidance and avoids protected demographic attributes.
- Includes prompt-injection resistance by treating candidate/JD content as untrusted data.

Current limitations:

- The prompt only treats historical successful hires as benchmarks.
- It does not receive or reason over rejected examples.
- It asks for ranking and scores, not a final qualification decision.
- It does not define hard gate behavior for missing must-have requirements.
- It does not calibrate candidate scores against historical accepted/rejected boundaries.
- It does not require explicit false-positive risk analysis.

Recommended prompt output changes:

- Add `decision`: `qualified`, `borderline`, or `not_qualified`.
- Add `decision_confidence`.
- Add `must_have_pass`.
- Add `deal_breakers`.
- Add `similar_hired_patterns`.
- Add `similar_rejected_patterns`.
- Add `risk_flags`.
- Add `decision_reason`, grounded in JD evidence and historical examples.

Recommended prompt logic changes:

- Apply JD must-have requirements before final scoring.
- Cap scores when hard requirements are missing.
- Compare each candidate against both similar hired and similar rejected historical examples.
- Separate "skill similarity" from "qualification decision."
- Require evidence from resume/JD text for every major decision.

## Current Findings

### High

1. Historical `REJECTED` outcomes are not used in candidate qualification.
   - Evidence: `backend/app/services/search.py` retrieves benchmarks through `historical_hires`, which only represents successful hires.
   - Evidence: `backend/app/models/db.py` has `Resume.status = rejected`, but no JD-specific rejected decision relationship.
   - Impact: the product cannot fully meet the stated goal of judging candidates using both `HIRED` and `REJECTED` history.
   - Recommendation: introduce a JD-resume outcome model and use both positive and negative examples in retrieval and LLM prompts.

2. The match flow produces ranking, not a calibrated qualification decision.
   - Evidence: `backend/app/prompts/match_rank.py` asks for ranked candidates and scores.
   - Impact: users may interpret scores as pass/fail decisions even though there is no historical threshold calibration.
   - Recommendation: add explicit decision output and deterministic threshold/gating logic.

### Medium

3. Docker/Postgres/pgvector integration has not been verified.
   - Evidence: only static inspection and local build/compile checks were run.
   - Impact: migration execution, extension availability, vector indexes, DB connectivity, and end-to-end API behavior may still fail in a clean environment.
   - Recommendation: run a clean integration pass: `docker compose up`, `alembic upgrade head`, `/api/health`, create JD, upload resume, run match, fetch match history.

4. `/api/health/ready` always reports ready.
   - Evidence: `backend/app/main.py` sets `ready = embedding_loaded or True`.
   - Impact: readiness does not actually prove BGE model availability or external dependency readiness.
   - Recommendation: either rename it to a lightweight health endpoint or make readiness check configurable and genuinely verify required dependencies.

5. Chinese lexical search remains weak.
   - Evidence: full-text search still uses Postgres `simple` config with `to_tsvector` / `plainto_tsquery`.
   - Impact: BM25 contribution for Chinese JD/resume text may be low; dense BGE retrieval likely carries most Chinese matching quality.
   - Recommendation: accept vector-heavy retrieval explicitly, or add skill-token/trigram/Chinese tokenizer support.

6. Frontend bearer token storage is suitable only for local/internal use.
   - Evidence: `frontend/src/api/client.ts` reads `agent-ta-auth-key` from `localStorage`.
   - Impact: vulnerable to token theft if XSS exists; not ideal for production.
   - Recommendation: keep documented as dev/internal, or replace with proper session/OAuth/httpOnly-cookie auth for production.

7. Large frontend bundle warning remains.
   - Evidence: Vite reports JS chunk over 500 kB after minification.
   - Impact: initial load may be heavier than necessary.
   - Recommendation: consider route-level dynamic imports or manual chunks after functional stabilization.

### Low

8. Generated artifacts/dependencies exist in the workspace.
   - Evidence: `frontend/node_modules` and `frontend/dist` are present locally.
   - Impact: if committed, repo size and review noise increase.
   - Recommendation: ensure `.gitignore` excludes generated artifacts and dependency folders.

9. Some terminal output still shows mojibake for Chinese comments/strings.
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

## Recommended Next Steps

1. Add a JD-specific outcome model for historical decisions.
2. Migrate existing `historical_hires` data into the new positive-outcome structure, or keep a compatibility layer.
3. Add rejected-case ingestion and management APIs.
4. Update benchmark retrieval to return both similar `HIRED` and similar `REJECTED` examples.
5. Update the LLM ranking prompt to output explicit qualification decisions.
6. Add deterministic must-have gating before or after LLM scoring.
7. Add held-out backtesting: hide known historical outcomes, run matching, and compare predictions with actual `HIRED` / `REJECTED` labels.
8. Run Docker/Postgres integration from a clean database.
9. Add backend integration tests for JD creation, resume upload, matching, match history, and historical outcome flows.
10. Add unit tests for LLM JSON parsing, ranking repair, `_build_jd_query_text`, prompt formatting, and chunk builders.
