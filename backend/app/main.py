"""FastAPI 应用入口"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import historical, jds, matches, outcomes, resumes, stats
from app.config import settings, validate_runtime_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化 embedding 模型、FTS5 表，校验配置"""
    validate_runtime_settings()

    from app.services.embedding import get_embedding_service
    emb_svc = get_embedding_service()
    start = time.perf_counter()
    _ = emb_svc.model
    logger.info("Embedding 模型预热完成，用时 %.2fs", time.perf_counter() - start)

    # 初始化 FTS5 全文搜索虚拟表（避免运行时并发创建）
    from app.database import AsyncSessionLocal
    from app.services.search import ensure_fts5_tables
    async with AsyncSessionLocal() as session:
        await ensure_fts5_tables(session)

    if not settings.deepseek_api_key:
        logger.warning(
            "DEEPSEEK_API_KEY 未设置 — LLM 解析和匹配功能将不可用。"
            "上传和搜索功能仍可使用，但不会产生结构化数据或匹配结果。"
        )

    yield


app = FastAPI(
    title="Agent_TA - HR 人才招聘智能助手",
    version="0.4",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(resumes.router, prefix="/api/resumes", tags=["简历管理"])
app.include_router(jds.router, prefix="/api/jds", tags=["JD 管理"])
app.include_router(matches.router, prefix="/api/match", tags=["匹配引擎"])
app.include_router(historical.router, prefix="/api/historical-hires", tags=["历史入职"])
app.include_router(outcomes.router, prefix="/api/candidate-outcomes", tags=["历史决策"])
app.include_router(stats.router, prefix="/api/stats", tags=["仪表盘"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "Agent_TA"}


@app.get("/api/health/ready")
async def readiness_check():
    """检查服务是否就绪（包括 embedding 模型加载状态和 API Key 配置）"""
    from app.services.embedding import get_embedding_service
    emb_svc = get_embedding_service()
    embedding_loaded = emb_svc.is_loaded
    embedding_available = embedding_loaded or emb_svc.is_available
    api_key_configured = bool(settings.deepseek_api_key)

    ready = embedding_available
    return {
        "ready": ready,
        "embedding_loaded": embedding_loaded,
        "embedding_available": embedding_available,
        "api_key_configured": api_key_configured,
        "service": "Agent_TA",
    }
