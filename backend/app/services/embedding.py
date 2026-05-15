"""BGE-M3 向量化服务 -- 单例模式，本地 CPU 运行

支持两种加载方式:
1. LOCAL_EMBEDDING_MODEL_PATH 环境变量 → 直接从本地路径加载（如 ModelScope 下载的模型）
2. 否则 → 从 HuggingFace 下载 BAAI/bge-m3
"""

import logging
import os
import threading
from pathlib import Path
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
        self._local_path = settings.local_embedding_model_path

    @classmethod
    def get_instance(cls) -> "EmbeddingService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def _resolve_model_path(self) -> str:
        """返回实际加载路径：本地路径 或 HuggingFace 模型名"""
        if self._local_path:
            path = Path(self._local_path)
            if path.exists():
                logger.info(f"使用本地模型: {path}")
                return str(path)
            else:
                logger.warning(f"LOCAL_EMBEDDING_MODEL_PATH 指向不存在的路径: {path}，回退到 HF 下载")
        return self._model_name

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            model_path = self._resolve_model_path()
            is_local = model_path != self._model_name

            if not is_local:
                os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")

            logger.info(f"加载 embedding 模型: {model_path}")
            try:
                self._model = SentenceTransformer(
                    model_path,
                    trust_remote_code=False,
                    local_files_only=is_local,
                )
            except Exception as e:
                if is_local:
                    logger.error(f"本地模型加载失败: {e}")
                    hint = f"请确认目录存在且包含 model.safetensors 和 config.json"
                else:
                    logger.error(f"Embedding 模型加载失败: {e}")
                    hint = f"请检查网络连接或设置 LOCAL_EMBEDDING_MODEL_PATH 指向本地模型"
                raise RuntimeError(
                    f"无法加载 embedding 模型: {model_path}。{hint}"
                ) from e

            actual_dim = self._model.get_sentence_embedding_dimension()
            if actual_dim != self._dim:
                raise ValueError(
                    f"Embedding 维度不匹配！模型 {self._model_name} 返回 {actual_dim} 维，"
                    f"但 EMBEDDING_DIM 配置期望 {self._dim} 维。"
                )
        return self._model

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def is_available(self) -> bool:
        """检查模型是否可用（不触发下载）"""
        if self._model is not None:
            return True
        # 如果配置了本地路径，快速检查文件是否存在
        if self._local_path:
            return (Path(self._local_path) / "model.safetensors").exists()
        # HF 模式：检查缓存
        import glob
        cache_root = os.environ.get(
            "SENTENCE_TRANSFORMERS_HOME",
            os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub"),
        )
        pattern = os.path.join(cache_root, "models--*bge-m3*", "snapshots", "*", "*.safetensors")
        return len(glob.glob(pattern)) > 0

    def encode(self, texts: list[str], show_progress: bool = False) -> list[list[float]]:
        """将文本列表转换为向量列表"""
        if not texts:
            return []
        try:
            embeddings = self.model.encode(
                texts,
                normalize_embeddings=True,
                show_progress_bar=show_progress,
                batch_size=32,
                convert_to_numpy=True,
            )
        except Exception as e:
            logger.error(f"Embedding 编码失败: {e}")
            raise
        return embeddings.tolist()

    def encode_single(self, text: str) -> list[float]:
        """将单个文本转换为向量"""
        results = self.encode([text])
        return results[0]


def get_embedding_service() -> EmbeddingService:
    return EmbeddingService.get_instance()
