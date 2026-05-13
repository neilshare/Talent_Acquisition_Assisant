"""BGE-M3 向量化服务 -- 单例模式，本地 CPU 运行"""

import logging
import threading
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """BGE-M3 embedding 服务（懒加载单例）"""

    _instance: Optional["EmbeddingService"] = None
    _lock = threading.Lock()

    def __init__(self):
        self._model = None
        self._model_name = settings.embedding_model_name
        self._dim = settings.embedding_dim

    @classmethod
    def get_instance(cls) -> "EmbeddingService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            logger.info(f"加载 embedding 模型: {self._model_name}")
            self._model = SentenceTransformer(self._model_name)
            actual_dim = self._model.get_sentence_embedding_dimension()
            if actual_dim != self._dim:
                raise ValueError(
                    f"Embedding 维度不匹配！模型 {self._model_name} 返回 {actual_dim} 维，"
                    f"但 EMBEDDING_DIM 配置期望 {self._dim} 维。"
                )
        return self._model

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def encode(self, texts: list[str], show_progress: bool = False) -> list[list[float]]:
        """将文本列表转换为向量列表"""
        if not texts:
            return []
        embeddings = self.model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=show_progress,
            batch_size=32,
            convert_to_numpy=True,
        )
        return embeddings.tolist()

    def encode_single(self, text: str) -> list[float]:
        """将单个文本转换为向量"""
        results = self.encode([text])
        return results[0]


def get_embedding_service() -> EmbeddingService:
    return EmbeddingService.get_instance()
