# Agent_TA — AI 项目指南

## 项目概述

Agent_TA 是一个 AI 驱动的 HR 人才招聘助手，支持简历上传、职位描述创建、基于 DeepSeek LLM + BGE-M3 语义向量搜索 + Rank Fusion 混合检索的人才匹配。中英文双语 UI。

## 技术栈

| 层级 | 技术 |
|------|------|
| **前端** | React 18, TypeScript 5.7, Vite 6, Mantine v7, React Router v7, i18next |
| **后端** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2.0 (async), Pydantic v2 |
| **数据库** | SQLite + sqlite-vec (向量) + FTS5 (全文搜索) |
| **AI/ML** | DeepSeek (LLM 解析+排序), BAAI/bge-m3 (sentence-transformers, 1024-dim) |
| **文档解析** | PyMuPDF (PDF), python-docx (DOCX) |
| **基础设施** | Docker Compose, Alembic (迁移), Fernet (PII 加密) |

## 项目结构

```
Agent_TA/
├── .claude/                # Claude Code 配置文件
├── .superpowers/           # Superpowers IDE 配置
├── .dev-logs/              # 开发日志
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口 + lifespan + health
│   │   ├── config.py            # Pydantic Settings (19 个可配置参数)
│   │   ├── database.py          # Async SQLAlchemy 引擎 + session
│   │   ├── middleware/auth.py   # Bearer token 认证
│   │   ├── models/db.py         # 7 个 ORM 模型
│   │   ├── models/schemas.py    # Pydantic 请求/响应 schema
│   │   ├── api/routes/          # resumes, jds, matches, historical, outcomes, stats
│   │   ├── services/            # deepseek_client, embedding, parser, pii, search
│   │   └── prompts/             # resume_extract, jd_extract, match_rank
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/                 # API 客户端 + 类型定义
│   │   ├── components/          # layout/ + shared/ (10 个共享组件)
│   │   ├── pages/               # 7 个页面
│   │   ├── hooks/               # useApi, useLanguage
│   │   ├── i18n/                # zh.json + en.json (120+ key)
│   │   └── theme/               # 颜色常量 + Mantine 主题
│   ├── vite.config.ts
│   └── package.json
├── docs/                        # REVIEW_REPORT.md, TEST_REPORT.md
├── tools/                       # 图表生成脚本 + diagrams/
├── Makefile                     # 开发快捷命令
├── AGENTS.md                    # 本文件 — AI 行为指南
├── rules.md                     # 编码规范
├── memory.md                    # 项目持久化上下文
├── docker-compose.yml
└── README.md
```

## 开发工作流

```bash
# 安装依赖
make install

# 启动开发服务器 (需要两个终端)
make dev-backend   # 终端1: uvicorn :8000 --reload
make dev-frontend  # 终端2: Vite :3000 (代理 /api → :8000)

# 或用 Docker
make docker-up
make docker-migrate
```

### 数据库迁移
```bash
make docker-migrate                    # Docker 环境
# 或
cd backend && alembic upgrade head      # 独立环境
```

### 质量检查
```bash
make typecheck    # TypeScript 类型检查
make lint         # Ruff + tsc
```

## 编码约定

### 通用
- 后端 Python 3.12+, 前端 TypeScript 5.7+
- 所有源文件 UTF-8 编码
- 前端类型定义集中在 `api/types.ts`
- Pydantic v2: 使用 `model_validate()` 替代 `from_orm()`
- SQLAlchemy 2.0 async 风格

### 前端
- Mantine v7 组件库, `createTheme()` 自定义主题
- i18next 国际化, 默认中文 (`localStorage` 持久化)
- React Router v7 声明式路由
- `useQuery<T>` / `useMutation<T, Args>` 泛型 hooks
- 颜色常量在 `theme/colors.ts`

### 后端
- FastAPI async endpoints, 路由在 `api/routes/`
- 变更端点和 PII 端点需 Bearer token 认证
- PII 数据 Fernet 加密存储
- 解析器需创建 raw_text chunk 作为降级后备
- DeepSeek API 有 transient retry 机制
- 配置使用 Pydantic Settings (`config.py`)

### 安全
- `.env` 不提交版本控制
- 生产环境更换 `PII_ENCRYPTION_KEY`
- 提示词注入: 指令层级分离系统提示词和不可信数据
- 并发上传: `IntegrityError` → 409

## 关键架构决策

1. **SQLite 替代 PostgreSQL**: 简化部署, sqlite-vec + FTS5
2. **双路 RAG**: Path 1 (候选检索) + Path 2 (历史标杆检索)
3. **Rank Fusion**: `α/(k+vec_rank) + β/(k+bm25_rank)`
4. **资格门控**: LLM 排序前确定性必备项检查, score_cap=69
5. **嵌入降级**: 模型加载失败时仅 LLM 解析
6. **中英文双语**: i18next, 默认中文

## 新增功能 (v0.4)

- **批量上传简历**: 同时选择多个文件，并发处理
- **JD 招聘人数**: 创建职位时指定招聘名额
- **候选人决策记录**: HIRED/REJECTED/SHORTLISTED/INTERVIEWED/WITHDRAWN
- **正面 + 负面标杆**: 已录用和已淘汰的候选人均参与匹配参考
- **匹配基准控制**: 可调整的基准参考设置
- **解析后备提示**: LLM 解析失败时回退显示原始文本
