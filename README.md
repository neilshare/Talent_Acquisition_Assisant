# Agent_TA — HR 人才招聘智能助手 / HR Talent Acquisition AI Assistant

> AI-powered HR recruitment assistant: upload resumes, create JDs, and match candidates using DeepSeek LLM + BGE-M3 semantic vector search + Rank Fusion hybrid retrieval.
>
> AI 驱动的人才招聘助手：上传简历、创建职位描述、基于 DeepSeek 大模型 + BGE-M3 语义向量搜索 + Rank Fusion 混合检索进行人才匹配。

---

## Architecture / 系统架构

```
┌────────────────────────────────────────────────────────┐
│                   User Browser / 用户浏览器               │
│                  http://localhost:3000                  │
└──────────────────────┬─────────────────────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────────────┐
│           Frontend / 前端 (Vite + React 18)             │
│  React Router v7 · Mantine UI v7 · i18n (zh/en)       │
│  Auth headers · URLSearchParams · Dark/Light theme     │
│  /api/* → proxy to backend:8000                        │
└──────────────────────┬─────────────────────────────────┘
                       │ /api/* (with Bearer auth)
                       ▼
┌────────────────────────────────────────────────────────┐
│         Backend / 后端 (FastAPI + Uvicorn)              │
│  Auth middleware · Input validation · CORS control     │
│  POST /api/resumes/upload    (parse resumes)           │
│  POST /api/jds/create        (parse JDs)              │
│  POST /api/match             (rank candidates)         │
│  GET  /api/stats             (dashboard metrics)       │
│  GET  /api/health/ready      (readiness check)         │
└──────┬──────────────────────┬─────────────────────────┘
       │                      │
       ▼                      ▼
┌──────────────┐    ┌────────────────────┐
│  DeepSeek API │    │  SQLite            │
│  (LLM parse + │    │  + sqlite-vec      │
│   ranking)    │    │  + FTS5            │
└──────────────┘    └────────────────────┘
       │                      │
       └──────────────────────┘
         Matching Pipeline / 匹配流水线:
         1. Parse JD → vector chunks           / 解析 JD → 向量块
         2. Parse resumes → vector chunks      / 解析简历 → 向量块
         3. Rank Fusion (vector + BM25) → top N / 混合检索 → Top N
         4. Qualification gates (must-have check) / 资格门控（必备项检查）
         5. Search benchmarks (hired + rejected) / 搜索标杆（已录用 + 已淘汰）
         6. LLM ranks top K + gate constraints → validated output / LLM 排序 + 门控约束 → 校验输出
```

---

## Tech Stack / 技术栈

| Layer / 层级 | Technology / 技术 |
|-------------|-------------------|
| **Frontend / 前端** | React 18, TypeScript 5.7, Vite 6, Mantine v7, React Router v7, i18next |
| **Backend / 后端** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2.0 (async), Pydantic v2 |
| **Database / 数据库** | SQLite, sqlite-vec, FTS5 |
| **AI/ML** | DeepSeek (LLM parsing + ranking), BAAI/bge-m3 (sentence-transformers, 1024-dim) |
| **Document / 文档解析** | PyMuPDF (PDF), python-docx (DOCX) |
| **Infra / 基础设施** | Docker Compose, Alembic (migrations), Fernet (PII encryption) |

---

## Project Structure / 项目结构

```
Agent_TA/
├── .gitignore                        # Excludes node_modules, dist, __pycache__, .env
├── docker-compose.yml                # Runs API with mounted SQLite data directory
├── README.md                         # This file / 本文件
├── data/
│   └── sample_jds/                   # Sample JD text files / 示例 JD 文本
│       └── senior-backend-engineer.txt
├── backend/
│   ├── Dockerfile                    # Python 3.12-slim image
│   ├── requirements.txt
│   ├── .env.example                  # Environment variable template / 环境变量模板
│   ├── alembic.ini                   # Migration config (URL overridden by env)
│   ├── alembic/
│   │   ├── env.py                    # Reads DATABASE_URL env var / 读取环境变量
│   │   └── versions/
│   │       └── 0001_initial_schema.py # Full schema + constraints + indexes
│   └── app/
│       ├── main.py                   # FastAPI app, CORS, lifespan, health/ready
│       ├── config.py                 # Pydantic Settings (19 configurable params)
│       ├── database.py               # Async SQLAlchemy engine + session
│       ├── middleware/
│       │   └── auth.py               # Bearer token auth dependency / Bearer 认证
│       ├── models/
│       │   ├── db.py                 # 7 ORM models (Resume, JD, MatchResult, etc.)
│       │   └── schemas.py            # Pydantic request/response schemas + Literal
│       ├── api/routes/
│       │   ├── resumes.py            # Upload, list, detail, status update (+ auth)
│       │   ├── jds.py                # Create, list, detail (+ auth on create)
│       │   ├── matches.py            # Run match, list history, get detail (+ auth)
│       │   ├── historical.py         # CRUD historical hires (+ auth, restore status)
│       │   └── stats.py              # Dashboard aggregate stats / 仪表盘统计
│       ├── services/
│       │   ├── deepseek_client.py    # LLM client (lazy settings, transient retry)
│       │   ├── embedding.py          # BGE-M3 (config-driven model/dim, batch=32)
│       │   ├── parser.py             # PDF/DOCX/TXT extraction, SHA-256 dedup
│       │   ├── pii.py                # PII detection + Fernet encryption
│       │   └── search.py            # Rank Fusion retrieval + subquery benchmarks
│       └── prompts/
│           ├── resume_extract.py     # LLM prompt for resume parsing
│           ├── jd_extract.py         # LLM prompt for JD parsing
│           └── match_rank.py         # LLM prompt + instruction hierarchy
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts                # Port 3000, /api proxy → :8000
│   ├── tsconfig.json
│   └── src/
│       ├── main.tsx                  # BrowserRouter + MantineProvider + colorScheme
│       ├── App.tsx                   # 7 React Router routes / 7 条路由
│       ├── vite-env.d.ts
│       ├── api/
│       │   ├── client.ts             # Auth headers + URLSearchParams
│       │   ├── types.ts              # All TypeScript interfaces
│       │   ├── jds.ts / resumes.ts / matches.ts / historical.ts / stats.ts
│       ├── theme/
│       │   ├── colors.ts             # Color palette / 颜色常量
│       │   └── mantineTheme.ts       # Mantine v7 createTheme()
│       ├── i18n/
│       │   ├── index.ts              # i18next (zh default, localStorage persist)
│       │   ├── zh.json               # 120+ Chinese translation keys
│       │   └── en.json               # 120+ English translation keys
│       ├── hooks/
│       │   ├── useApi.ts             # useQuery<T> / useMutation<T, Args>
│       │   └── useLanguage.ts        # Language persistence / 语言持久化
│       ├── components/
│       │   ├── layout/               # AppLayout, Header, Sidebar
│       │   └── shared/               # 10 reusable components / 10 个共享组件
│       └── pages/
│           ├── Dashboard/            # Stats cards + activity timeline / 仪表盘
│           ├── JDPage/               # JD list, create modal, detail modal / 职位管理
│           ├── ResumePage/           # Upload, list, detail, mark hired / 简历管理
│           ├── MatchPage/            # JD selector + ranked candidate cards / 人才匹配
│           ├── HistoryPage/          # Tabs: match history + hire records / 历史记录
│           ├── ComparisonPage/       # Side-by-side candidate comparison / 简历对比
│           └── SettingsPage/         # Theme settings + system status / 系统设置
```

---

## Quick Start / 快速开始

### Prerequisites / 前置条件

- Docker & Docker Compose
- Node.js ≥ 18
- DeepSeek API key → [Get one / 获取](https://platform.deepseek.com)

### 1. Configure Environment / 配置环境变量

```bash
# Copy the example file / 复制模板文件
cp backend/.env.example backend/.env

# Edit backend/.env with your API key / 编辑 backend/.env 填入你的 API Key
# Required / 必填: DEEPSEEK_API_KEY=sk-your-key-here
# Optional / 可选: AUTH_API_KEY, CORS_ORIGINS, EMBEDDING_MODEL_NAME, etc.
```

### 2. Start Backend / 启动后端

```bash
# Start API server with SQLite data mounted at backend/data
# 启动 API 服务，SQLite 数据挂载在 backend/data
docker compose up -d

# Initialize database schema (tables + indexes + constraints)
# 初始化数据库（表 + 索引 + 约束）
docker compose exec api alembic upgrade head

# Verify health / 验证健康状态
curl http://localhost:8000/api/health
# → {"status":"ok","service":"Agent_TA"}

# Check readiness (embedding + API key status) / 检查就绪状态
curl http://localhost:8000/api/health/ready
# → {"ready":true,"embedding_loaded":false,"api_key_configured":true,"service":"Agent_TA"}
```

### 3. Start Frontend / 启动前端

```bash
cd frontend
npm install
npm run dev
```

Open / 打开 **http://localhost:3000**

---

## API Endpoints / API 端点

### Resumes / 简历 (`/api/resumes`)

| Method | Path | Auth | Description / 描述 |
|--------|------|------|-------------------|
| `POST` | `/upload` | Required | Upload & parse resume / 上传并解析简历 |
| `GET` | `/` | — | List resumes (paginated) / 简历列表（分页） |
| `GET` | `/{id}` | PII only | Get resume detail; `show_pii=true` requires auth / 简历详情 |
| `PATCH` | `/{id}/status` | Required | Update status (`candidate`/`hired`/`rejected`) / 更新状态 |

### JDs / 职位 (`/api/jds`)

| Method | Path | Auth | Description / 描述 |
|--------|------|------|-------------------|
| `POST` | `/create` | Required | Create & parse JD / 创建并解析职位 |
| `GET` | `/` | — | List JDs (paginated, filter by `open`/`closed`) / 职位列表 |
| `GET` | `/{id}` | — | Get JD detail / 职位详情 |

### Match / 匹配 (`/api/match`)

| Method | Path | Auth | Description / 描述 |
|--------|------|------|-------------------|
| `POST` | `/` | Required | Run matching (2-path RAG + LLM ranking) / 执行匹配 |
| `GET` | `/` | — | List match history (paginated) / 匹配历史列表 |
| `GET` | `/{match_id}` | — | Get match result detail / 匹配结果详情 |

### Historical Hires / 历史入职 (`/api/historical-hires`)

| Method | Path | Auth | Description / 描述 |
|--------|------|------|-------------------|
| `POST` | `/` | Required | Record a hire (creates benchmark, sets resume→hired) / 标记入职 |
| `GET` | `/` | — | List all historical hires (paginated) / 历史入职列表 |
| `DELETE` | `/{id}` | Required | Delete record (restores status if no remaining hires) / 删除 |

### Candidate Outcomes / 候选人结果 (`/api/candidate-outcomes`)

| Method | Path | Auth | Description / 描述 |
|--------|------|------|-------------------|
| `POST` | `/` | Required | Create outcome (hired/rejected/shortlisted/interviewed/withdrawn) / 创建结果 |
| `GET` | `/` | — | List outcomes (filter by jd_id, resume_id, outcome) / 列出结果 |
| `PATCH` | `/{id}` | Required | Update outcome (syncs resume status) / 更新结果 |
| `DELETE` | `/{id}` | Required | Delete outcome (restores resume status) / 删除结果 |

### System / 系统

| Method | Path | Description / 描述 |
|--------|------|-------------------|
| `GET` | `/api/health` | Basic health check / 基础健康检查 |
| `GET` | `/api/health/ready` | Readiness check (embedding + API key) / 就绪检查 |
| `GET` | `/api/stats` | Dashboard aggregate stats / 仪表盘统计数据 |

---

## Features / 功能特性

### Resume Management / 简历管理
- Upload PDF, DOCX, or TXT resumes / 上传 PDF/DOCX/TXT 简历
- **Bulk upload**: select multiple files at once, processed concurrently / 批量上传：可同时选择多个文件，并发处理
- Automatic PII redaction: name, email, phone encrypted at rest (Fernet) / 自动脱敏：姓名、邮箱、电话加密存储
- Structured extraction via DeepSeek LLM: skills (with years/level), work history, education, certifications, languages / DeepSeek 结构化提取
- Deduplication via SHA-256 content hash (concurrent-safe with IntegrityError handling) / SHA-256 去重（并发安全）
- **Always searchable**: raw text chunk created even when LLM parsing fails / 始终可搜索：LLM 失败时仍创建 raw_text 块
- Calculated `parse_confidence` based on field fill rate / 基于字段填充率的解析置信度

### JD Management / 职位管理
- AI-powered structured parsing: required/preferred skills (importance + min years), education, salary, responsibilities, domain, languages / AI 结构化解析
- Rich query text for retrieval: skills + responsibilities + domain + education + languages / 丰富检索文本
- **Vacancy count**: specify number of open positions when creating a JD / 招聘人数：创建 JD 时指定招聘名额
- **Status management**: open / closed toggle per JD / 职位状态管理：开放/关闭切换

### Talent Matching / 人才匹配
- **Rank Fusion**: Reciprocal Rank Fusion (`α/(k+vec_rank) + β/(k+bm25_rank)`) for calibrated hybrid scoring / 排序融合：校准后的混合评分
- **Two-path RAG**: Path 1 (candidate retrieval) + Path 2 (benchmark retrieval from historical hires) / 双路 RAG 检索
- **Benchmark retrieval fixed**: subquery selects globally most similar JDs, not per-JD best / 修正后的标杆检索（全局最相似）
- **Batch benchmark lookup**: single query replaces N+1 loop / 批量查询替代 N+1
- **LLM ranking validation**: resume ID verification, score clamping 0-100, re-ranking, duplicate removal, missing candidate fallback / LLM 排序校验
- **Token budget control**: `LLM_RANK_TOP_K` limits candidates sent to LLM (default 15) / Token 预算控制
- **Prompt injection mitigation**: instruction hierarchy separates trusted system prompt from untrusted data / 提示注入缓解
- **Match baseline controls**: adjustable baseline reference settings per match / 匹配基准控制：每次匹配可调整基准参考设置
- **Fallback parse hints**: when LLM parsing fails, raw text and available fields are shown as fallback / 解析后备提示：LLM 解析失败时显示原始文本和可用字段

### Qualification Gates / 资格门控
- **Deterministic must-have check** before LLM ranking: skills, minimum experience, language, certifications / 在 LLM 排名前执行确定性必备项检查
- Failed gates apply `score_cap=69` (can't exceed "basic match") and force `must_have_pass=false` / 门控失败时应用分数上限 69，标记为"未通过必备项"
- LLM instruction hierarchy enforces gate results over model output / 提示词指令层级确保门控结果优先于模型输出

### Candidate Outcome Tracking / 候选人结果跟踪
- Record per (JD, Resume) decisions: `hired`, `rejected`, `shortlisted`, `interviewed`, `withdrawn` / 记录每对 JD-简历的决策结果
- Outcomes sync resume status automatically (hired/rejected ↔ candidate) / 结果自动同步简历状态
- Positive benchmarks (hired) + Negative benchmarks (rejected) both used in matching / 正面标杆（已录用）和负面标杆（已淘汰）均参与匹配
- Full CRUD via `/api/candidate-outcomes` / 通过 API 完整 CRUD

### Dashboard / 仪表盘
- Aggregate stats: total JDs, resumes, matches, hire rate / 聚合统计
- Recent activity timeline from DB / 数据库实时动态时间线

### Resume Comparison / 简历对比
- Side-by-side attribute comparison: position, experience, education, skills, languages / 并排对比
- Color-coded difference highlighting / 差异高亮

### Security / 安全
- Bearer token auth on all mutating + PII endpoints (`AUTH_API_KEY`) / Bearer 认证保护变更端点和 PII
- CORS origins configurable via `CORS_ORIGINS` (credentials disabled) / 可配置 CORS
- Configurable per-environment — leave auth empty for local dev / 开发环境留空跳过认证

### Theme & Language / 主题与语言
- Dark / Light / Auto theme (Mantine `localStorageColorSchemeManager`) / 深色/浅色/自动主题
- Chinese / English UI (zh/en, localStorage persistent) / 中英文界面

---

## Configuration Reference / 配置参考

### Backend Environment Variables / 后端环境变量 (`backend/.env`)

| Variable / 变量 | Required / 必填 | Default / 默认值 | Description / 描述 |
|----------|----------|---------|-------------|
| `DEEPSEEK_API_KEY` | **Yes** | — | DeepSeek API key / 密钥 |
| `DEEPSEEK_BASE_URL` | No | `https://api.deepseek.com` | API endpoint / 端点 |
| `DEEPSEEK_MODEL` | No | `deepseek-chat` | Model name / 模型名称 |
| `DATABASE_URL` | No | `sqlite+aiosqlite:///data/agent_ta.db` | SQLite DB connection string / SQLite 数据库连接 |
| `ENVIRONMENT` | No | `development` | Runtime mode; production validates secrets / 运行环境 |
| `ALLOW_UNAUTHENTICATED_DEV` | No | `true` | Explicit local auth bypass / 显式开发认证绕过 |
| `AUTH_API_KEY` | Production | (empty) | API auth key; required in production / 生产必填 |
| `RESUME_EXTRACT_TIMEOUT_SECONDS` | No | `30` | Resume LLM parsing timeout / 简历解析超时 |
| `JD_EXTRACT_TIMEOUT_SECONDS` | No | `6` | JD LLM parsing timeout / JD 解析超时 |
| `MATCH_RANK_TIMEOUT_SECONDS` | No | `90` | Match ranking timeout / 匹配排序超时 |
| `CORS_ORIGINS` | No | `http://localhost:3000` | Comma-separated origins / 逗号分隔的来源 |
| `EMBEDDING_MODEL_NAME` | No | `BAAI/bge-m3` | Sentence-transformers model / 模型名称 |
| `EMBEDDING_DIM` | No | `1024` | Vector dimension (asserted at load) / 向量维度（加载时校验） |
| `TOP_K_CANDIDATES` | No | `50` | Retrieval candidate count / 检索候选数 |
| `TOP_K_BENCHMARKS` | No | `5` | Benchmark count / 标杆数量 |
| `LLM_RANK_TOP_K` | No | `15` | Candidates sent to LLM / 发给 LLM 的候选数 |
| `HYBRID_ALPHA` | No | `0.7` | Vector weight in Rank Fusion / 向量权重 |
| `PII_ENCRYPTION_KEY` | No | `dev-only-...` | 32-byte Fernet key (change in production!) / 生产环境务必更换 |

### Ports / 端口

| Service / 服务 | Port / 端口 | Config Location / 配置位置 |
|---------|------|----------------|
| Frontend dev server / 前端 | 3000 | `frontend/vite.config.ts` |
| Backend API / 后端 | 8000 | `docker-compose.yml` |

---

## Database Schema / 数据库模式

| Table / 表 | Purpose / 用途 | Key Constraints & Indexes / 约束与索引 |
|-------|---------|-------------|
| `resumes` | Uploaded resumes + structured data | `source_hash` (UNIQUE), `status` CHECK, index |
| `resume_pii` | Encrypted PII (1:1 FK) | `resume_id` FK CASCADE, UNIQUE |
| `resume_chunks` | Chunked text + 1024-dim embeddings | `resume_id` FK CASCADE, sqlite-vec BLOB embeddings, FTS5 runtime table |
| `jds` | Job descriptions + structured data | `status` CHECK, index |
| `jd_chunks` | Chunked JD text + 1024-dim embeddings | `jd_id` FK CASCADE, sqlite-vec BLOB embeddings, FTS5 runtime table |
| `historical_hires` | Successful placements (benchmarks) | `jd_id` FK CASCADE, `resume_id` FK CASCADE, UNIQUE(jd_id, resume_id) |
| `candidate_outcomes` | Per (JD,Resume) decisions | `jd_id`+`resume_id` UNIQUE, outcome CHECK (hired/rejected/shortlisted/interviewed/withdrawn), indexes on jd_id, resume_id, outcome |
| `match_results` | Cached match outputs | `jd_id` FK CASCADE, index |

SQLite runtime search uses `sqlite-vec` for vector distance and FTS5 virtual tables/triggers for lexical search.

---

## Development / 开发

### Backend (standalone) / 后端独立运行

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Uses SQLite + sqlite-vec. The default database path is `backend/data/agent_ta.db` when run from `backend/`.

### Database Migrations / 数据库迁移

```bash
# Generate migration after model changes / 模型变更后生成迁移
cd backend && alembic revision --autogenerate -m "description"

# Apply migrations / 应用迁移
cd backend && alembic upgrade head
```

> **Note**: Alembic reads `DATABASE_URL` from the environment first, then falls back to `backend/.env` settings.

### Frontend / 前端

```bash
cd frontend
npm run dev      # Dev server on :3000 (proxies /api → :8000)
npm run build    # Production build (tsc + vite build)
npm run preview  # Preview production build
```

### Type Checking / 类型检查

```bash
cd frontend
npx tsc --noEmit
```

---

## How Matching Works / 匹配原理

```
1. Upload resumes / 上传简历
   → DeepSeek extracts structured data / 提取结构化数据
   → Chunked + vectorized (BGE-M3, 1024-dim, normalized) / 分块+向量化
   → Always includes raw_text chunk as fallback / 始终含 raw_text 后备块

2. Create a JD / 创建职位
   → DeepSeek extracts requirements / 提取职位要求
   → Rich query text: skills + responsibilities + domain + education + languages

3. Click "Start Matching" / 点击开始匹配
   a. Build JD embedding from enriched query text / 构建 JD 向量
   b. Separate vector & BM25 retrieval → Rank Fusion scoring / 分别检索后融合
   c. Top N candidates (configurable, default 50) / 前 N 名候选人
   d. Run qualification gates on each candidate (must-have skills, experience, language, certs) → score_cap, must_have_pass / 对每位候选人执行资格门控检查
   e. Search similar historical JDs → positive benchmarks (hired) + negative benchmarks (rejected) / 搜索相似历史 JD → 正面标杆 + 负面标杆
   f. Send top K to DeepSeek with gate results + dual benchmark context / 发送给 LLM 排名，附带门控结果 + 双标杆上下文
   g. Validate output: apply score_cap, enforce must_have_pass, inject deal_breakers, re-rank, dedup / 校验输出：应用分数上限、强制门控、注入失败项、重排、去重
   h. Results cached in match_results table / 结果缓存
```

---

## Security Notes / 安全说明

- **PII Encryption / PII 加密**: Names, emails, phones encrypted with Fernet (symmetric) in `resume_pii` table, separate from main resume data
- **API Key / API 密钥**: Stored server-side in `backend/.env` only — never exposed to frontend / 仅后端存储，不暴露给前端
- **API Authentication / API 认证**: Mutating endpoints require `Authorization: Bearer <AUTH_API_KEY>` when configured; PII access (`show_pii=true`) is auth-gated
- **Prompt Injection / 提示注入**: System prompt includes explicit instruction hierarchy — untrusted candidate/JD data must not override system instructions
- **CORS**: Origins configurable via `CORS_ORIGINS`; `allow_credentials` disabled by default
- **DB Credentials / 数据库凭据**: Defaults for local dev only — change before production deployment
- **PII Encryption Key / PII 加密密钥**: Default key is hardcoded for dev — set `PII_ENCRYPTION_KEY` to a proper 32-byte key in production
- **Concurrent Uploads / 并发上传**: `IntegrityError` caught and returned as 409 (duplicate) — no 500 race condition

---

## Encoding Notes / 编码说明

All source files are **UTF-8** encoded. If Chinese characters display incorrectly / 如中文显示乱码:

- **PowerShell**: Run `chcp 65001` before opening files, or use a CJK-capable font (e.g., Cascadia Code, Microsoft YaHei Mono)
- **VS Code**: Click the encoding indicator in the status bar → "Reopen with Encoding → UTF-8"
- **Linux/macOS**: Modern terminals handle UTF-8 natively
- **Git**: Use `git config core.autocrlf input` on Linux/macOS to preserve LF line endings
