# Agent_TA 全项目评审报告

评审日期：2026-05-15  
评审范围：后端 FastAPI/SQLAlchemy/LLM/RAG、前端 React/Mantine/API 契约、数据库迁移、Docker/脚本、配置参数、测试与开发体验。  
评审方法：静态代码审查 + 关键路径交叉核对 + 现有测试/前端构建验证。

## 结论摘要

项目的业务方向清晰：以 JD、简历、历史录用/拒绝结果为依据，完成候选人检索、资格门控和 LLM 排序。代码已经具备核心雏形，包括简历/JD 解析、PII 脱敏、BGE-M3 向量、FTS5、Rank Fusion、历史 outcome、匹配结果持久化和前端工作流。

当前主要风险不是单个函数质量，而是“架构事实不统一”：说明文档和部分代码宣称 SQLite + sqlite-vec，但 Docker、Alembic、requirements、`.env.example` 仍停留在 PostgreSQL/pgvector 体系。这会让新环境部署、迁移、CI、线上可用性出现高概率失败。

优先级建议：先统一数据库路线，其次修正认证/PII/超时和检索排序的可靠性，再补齐端到端测试。

## 验证结果

| 检查项 | 命令 | 结果 |
| --- | --- | --- |
| 后端测试，从仓库根目录 | `python -m unittest discover -s backend/tests` | 失败：系统 Python 缺依赖，且 `app` 模块不可导入 |
| 后端测试，从 `backend/` 虚拟环境 | `venv/bin/python -m unittest discover -s tests` | 通过：4 tests OK |
| 前端构建 | `npm run build` | 通过，有 Vite chunk > 500 kB 警告 |

## 关键发现

### P0：数据库架构与部署配置互相冲突

代码默认数据库是 SQLite：`backend/app/config.py:7`，运行时连接钩子固定加载 `sqlite_vec` 并执行 SQLite PRAGMA：`backend/app/database.py:21`。但 Docker 使用 PostgreSQL/pgvector：`docker-compose.yml:4`、`docker-compose.yml:28`；Alembic 初始迁移创建 PostgreSQL extension 和 `pgvector.Vector`：`backend/alembic/versions/0001_initial_schema.py:24`、`backend/alembic/versions/0001_initial_schema.py:65`；`.env.example` 也指向 PostgreSQL：`backend/.env.example:2`。

影响：`docker compose up` 后 API 会用 PostgreSQL URL，但 `database.py` 仍尝试按 aiosqlite 内部结构访问连接并加载 `sqlite_vec`，极可能启动失败。迁移也不能代表当前 ORM 的 SQLite/String/BLOB 结构。

建议：明确唯一数据库目标。如果产品目标是 AGENTS.md 所述 SQLite + sqlite-vec + FTS5，则删除 PostgreSQL 容器、移除 `asyncpg/pgvector` 迁移依赖，重写 Alembic 为 SQLite 迁移，并在 requirements 中加入 `aiosqlite`、`sqlite-vec`。如果保留 PostgreSQL，则需要重写 `database.py`、搜索 SQL、FTS 和 embedding 存储方式。

### P0：依赖文件与实际运行依赖不一致

`requirements.txt` 包含 `asyncpg` 和 `pgvector`：`backend/requirements.txt:4`、`backend/requirements.txt:14`，但当前代码实际依赖 `aiosqlite` 和 `sqlite_vec`：`backend/app/config.py:7`、`backend/app/database.py:24`、`backend/app/services/search.py:24`。这些依赖不在 requirements 中。

影响：干净环境按文档 `make install` 后，SQLite 路线无法保证可运行；Docker 镜像也不会安装 sqlite-vec。

建议：让依赖文件跟目标数据库一致，并增加一个 import smoke test：`python -c "from app.main import app"`。

### P1：认证默认开放，PII 原文仍完整落库

`AUTH_API_KEY` 默认空值，`require_auth` 在空 key 时直接放行：`backend/app/config.py:16`、`backend/app/middleware/auth.py:24`。简历上传时只把脱敏文本发给 LLM，但数据库 `resumes.raw_text` 仍保存完整原文：`backend/app/api/routes/resumes.py:61`、`backend/app/api/routes/resumes.py:93`。`show_pii=true` 且未配置 auth key 时也允许查看原始简历：`backend/app/api/routes/resumes.py:172`。

影响：开发模式方便，但一旦误部署到共享环境，所有变更端点和原始简历内容都可能无认证暴露。PII 加密表存在，但当前详情接口没有从加密 PII 表解密展示，安全模型不够闭环。

建议：增加 `ENVIRONMENT` 或 `ALLOW_UNAUTHENTICATED_DEV=true` 显式开关；生产启动时强制要求 `AUTH_API_KEY` 和非默认 `PII_ENCRYPTION_KEY`。同时将原始 PII 存储策略写清楚：要么 raw_text 也加密，要么只存 redacted_text，PII 字段通过单独权限解密。

### P1：LLM 超时策略不一致，简历上传可能长时间挂起

JD 创建和匹配使用 `asyncio.wait_for`：`backend/app/api/routes/jds.py`、`backend/app/api/routes/matches.py:72`，但简历上传直接调用 `deepseek.chat_json`：`backend/app/api/routes/resumes.py:65`。DeepSeek client 的 httpx 超时硬编码为 120 秒，并且 transient retry 最多 3 次：`backend/app/services/deepseek_client.py:45`、`backend/app/services/deepseek_client.py:48`。

影响：简历上传在 API 失败、网络抖动或模型慢响应时，可能阻塞数分钟，前端体验和并发吞吐都会受影响。

建议：为 resume extract 增加独立配置，例如 `resume_extract_timeout_seconds`，并统一所有 LLM 调用的 timeout、retry、fallback 策略。

### P1：readiness 语义错误，启动后可能长期返回未就绪

lifespan 注释写“启动时初始化 embedding 模型”，但实际只创建单例，没有访问 `.model` 加载模型：`backend/app/main.py:17`、`backend/app/main.py:19`。readiness 又以 `emb_svc.is_loaded` 作为 ready 条件：`backend/app/main.py:69`、`backend/app/main.py:72`。

影响：服务启动后 `/api/health/ready` 很可能返回 `ready=false`，直到某个请求触发 embedding 加载；如果部署平台依赖 readiness，会误判服务不可用。

建议：二选一：启动时真正加载模型并接受冷启动成本，或 readiness 改为检查 `is_available`/数据库/配置，不要求已加载。

### P1：检索分数尺度不适合直接转成 0-100 排名分

Rank Fusion 返回的是倒数排名融合分：`backend/app/services/search.py:17`，通常数量级约 0.01。fallback 排名把该分数乘以 100：`backend/app/api/routes/matches.py:256`，结果大多会落在 1 分左右。LLM 省略候选时也使用同样逻辑：`backend/app/api/routes/matches.py:303`。

影响：LLM 不可用时，候选人会被系统性低估，`decision_from_score` 几乎都变成 `not_qualified`，这与检索排名的含义不一致。

建议：将 retrieval rank 映射为相对分数，例如 top1=85、末位=50，或归一化 fusion score 后再用于 fallback。报告中要明确 LLM 分数和检索分数不是同一标尺。

### P1：历史入职与 outcome 模型存在重复写入和状态同步边界

创建 historical hire 会同时写 `HistoricalHire` 和 `CandidateOutcome(hired)`：`backend/app/api/routes/historical.py:40`、`backend/app/api/routes/historical.py:48`，但重复赋值 `resume.status = "hired"` 出现两次：`backend/app/api/routes/historical.py:57`、`backend/app/api/routes/historical.py:60`。若 `CandidateOutcome` 已存在但 `HistoricalHire` 不存在，提交会因 unique constraint 失败，但错误提示只说 historical hire 已存在：`backend/app/api/routes/historical.py:64`。

影响：兼容接口和新 outcome 接口之间的源头权威不清晰，后续删除、更新、状态恢复容易出现意外。

建议：让 `candidate_outcomes` 成为唯一事实来源，`historical_hires` 作为视图或兼容层；或者在服务层抽象“录用决策”，避免两个路由各自维护状态。

### P2：Vite 代理端口与 Makefile 后端端口不一致

Makefile 后端开发命令启动 `:8000`：`Makefile` 的 `dev-backend`，但 Vite 代理指向 `localhost:8001`：`frontend/vite.config.ts:9`。

影响：按 README/Makefile 启动前后端后，前端 API 请求会代理到错误端口。

建议：统一为 8000，或将端口抽为 `.env` 中的 `VITE_API_PROXY_TARGET`。

### P2：Alembic 与 ORM 类型不一致

ORM 主键是 `String(36)`：`backend/app/models/db.py`，迁移是 `sa.UUID()`：`backend/alembic/versions/0001_initial_schema.py:31` 等。ORM embedding 是 `LargeBinary`，迁移是 `Vector(1024)`：`backend/alembic/versions/0001_initial_schema.py:65`。

影响：即使暂时不用迁移，未来 autogenerate 和线上 schema 演进都会不可信。

建议：在统一数据库路线后，重新生成 baseline migration，并增加 schema drift 检查。

### P2：前端构建通过但包体偏大

`npm run build` 通过，但 Vite 提示 main JS chunk 554.11 kB，超过 500 kB。当前单页全部路由静态引入：`frontend/src/App.tsx`。

影响：首屏加载可能偏慢，尤其在内网机器配置普通或模型服务同机运行时更明显。

建议：对页面路由做 `React.lazy` 分包，优先拆 `MatchPage`、`ComparisonPage`、`HistoryPage`。

## 架构一致性评估

| 维度 | 当前状态 | 评估 |
| --- | --- | --- |
| 业务架构 | JD/Resume/Outcome/Match 分层清晰 | 方向正确 |
| 数据库路线 | SQLite 代码与 PostgreSQL 部署并存 | 高风险 |
| 检索架构 | 向量 + FTS5 + RRF，概念合理 | 需要分数校准 |
| LLM 架构 | 解析、排序、fallback 基本齐备 | 超时和错误策略需统一 |
| 安全 | 有 Bearer auth 和 PII 表 | 默认开放和 raw_text 明文是主要风险 |
| 前后端契约 | 类型大体一致，构建通过 | 端口配置和错误格式仍需整理 |
| 测试 | 有 4 个后端关键单测，前端 build 通过 | 缺集成测试和干净环境验证 |

## 参数审查

| 参数 | 当前值 | 建议 |
| --- | --- | --- |
| `database_url` | 默认 SQLite，但 env/docker 是 PostgreSQL | 统一路线 |
| `deepseek_model` | `deepseek-v4-pro`，env example 为 `deepseek-chat` | 统一默认，并确认真实可用模型名 |
| `jd_extract_timeout_seconds` | 6 秒 | 合理，但需监控 fallback 比例 |
| `match_rank_timeout_seconds` | 90 秒 | 可接受，但建议按候选数动态设定 |
| `llm_rank_top_k` | 15 | 合理，需确保不大于 retrieval top_k |
| `hybrid_alpha` | 0.7 | 合理起点，建议通过离线评测校准 |
| `pii_encryption_key` | 开发默认值 | 生产必须启动校验 |
| `cors_origins` | `localhost:3000` | 开发 OK，生产需显式配置 |

## 建议路线图

1. 先统一数据库目标：SQLite 路线则重写 Docker/Alembic/requirements；PostgreSQL 路线则重写 database/search/embedding 存储。
2. 修复开发入口：Vite proxy 改 8000，新增 `make test-backend`，从 `backend/` 正确运行测试。
3. 加固安全启动：生产环境强制 auth key、PII key、CORS 白名单，避免默认开放。
4. 统一 LLM 超时：resume/JD/match 三条路径都使用配置化 timeout 和 fallback。
5. 校准匹配分数：区分 retrieval score、LLM score、gate cap，并增加 fallback 排名测试。
6. 补集成测试：API app import、SQLite schema 初始化、上传简历、创建 JD、记录 outcome、运行 match。
7. 前端做路由级代码分割，并统一 API 错误响应展示。

## 总体判断

这是一个已经进入“能形成产品闭环”的项目，而不是纯原型。但在进入稳定部署前，需要先清理数据库和配置这一层的冲突。只要这条主线统一，后续的安全加固、评测校准和前端体验优化都能比较顺地推进。

## Implementation Follow-Up

2026-05-15 已按 SQLite + sqlite-vec 单一路线完成第一轮整改：

- 已将 `requirements.txt`、`.env.example`、`docker-compose.yml` 统一到 SQLite + sqlite-vec。
- 已为非 SQLite `DATABASE_URL` 增加启动前 fail-fast 校验。
- 已将 Alembic baseline 改为 SQLite 兼容 schema，并修复 Alembic env 导入路径。
- 已将认证绕过改为显式 `ALLOW_UNAUTHENTICATED_DEV`，并增加生产环境 secret 校验。
- 已为简历 LLM 解析增加配置化 timeout 和 fallback。
- 已修正 readiness，使懒加载 embedding 模型不会导致长期 false negative。
- 已将 fallback 匹配分数从 raw RRF 小数改为 rank-based 0-100 分数。
- 已清理 historical hire 与 candidate outcome 的冲突提示和重复状态赋值。
- 已统一 Vite 代理端口到 8000，并新增 `make test-backend`。

仍建议单独继续的事项：

- 决定 `resumes.raw_text` 是否应加密或改存 redacted text；这涉及数据迁移和 UI 展示策略。
- 为前端关键流程补浏览器级测试。
- 等历史 outcome 数据足够后，做离线 backtesting 和阈值校准。
