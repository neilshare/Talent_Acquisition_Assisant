"""应用配置管理"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///data/agent_ta.db"
    environment: str = "development"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-pro"
    resume_extract_model: str = "deepseek-v4-flash"
    jd_extract_model: str = "deepseek-v4-flash"
    match_rank_model: str = "deepseek-v4-flash"
    resume_extract_max_tokens: int = 2048
    jd_extract_max_tokens: int = 2048
    resume_extract_timeout_seconds: float = 30.0
    jd_extract_timeout_seconds: float = 20.0
    match_rank_timeout_seconds: float = 90.0
    match_rank_max_tokens: int = 8192

    # API 认证（留空表示允许所有请求，仅用于开发环境）
    allow_unauthenticated_dev: bool = True
    auth_api_key: str = ""

    # CORS
    cors_origins: str = "http://localhost:3000"

    # Embedding 模型
    embedding_model_name: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    # 本地模型路径（设置后跳过 HF 下载，直接从本地加载）
    local_embedding_model_path: str = ""

    # 检索参数
    top_k_candidates: int = 50
    top_k_benchmarks: int = 5
    llm_rank_top_k: int = 5  # 发给 LLM 排名的候选人数量（≤ retrieval top_k）
    hybrid_alpha: float = 0.7  # 向量权重 (1-alpha = BM25 权重)

    # PII 加密密钥（生产环境应从 KMS 获取）
    pii_encryption_key: str = "dev-only-change-in-production-32bytes!"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()


def validate_runtime_settings() -> None:
    """Fail fast on unsafe production configuration."""
    if settings.environment.lower() != "production":
        return

    if not settings.auth_api_key:
        raise RuntimeError("AUTH_API_KEY is required in production")

    if settings.pii_encryption_key == "dev-only-change-in-production-32bytes!":
        raise RuntimeError("PII_ENCRYPTION_KEY must be changed in production")
