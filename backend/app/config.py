"""应用配置管理"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://agent_ta:agent_ta_dev@localhost:5432/agent_ta"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    # API 认证（留空表示允许所有请求，仅用于开发环境）
    auth_api_key: str = ""

    # CORS
    cors_origins: str = "http://localhost:3000"

    # Embedding 模型
    embedding_model_name: str = "BAAI/bge-m3"
    embedding_dim: int = 1024

    # 检索参数
    top_k_candidates: int = 50
    top_k_benchmarks: int = 5
    llm_rank_top_k: int = 15  # 发给 LLM 排名的候选人数量（≤ retrieval top_k）
    hybrid_alpha: float = 0.7  # 向量权重 (1-alpha = BM25 权重)

    # PII 加密密钥（生产环境应从 KMS 获取）
    pii_encryption_key: str = "dev-only-change-in-production-32bytes!"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
