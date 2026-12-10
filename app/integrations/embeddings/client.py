import threading
from typing import TYPE_CHECKING

from app.config import settings

if TYPE_CHECKING:
    from fastembed import TextEmbedding

FASTEMBED_MODEL_PREFIX = "sentence-transformers/"


def qualify_model_name(model_name: str) -> str:
    return model_name if "/" in model_name else f"{FASTEMBED_MODEL_PREFIX}{model_name}"


class EmbeddingClient:
    def __init__(self, model_name: str | None = None, cache_dir: str | None = None) -> None:
        self._model_name = qualify_model_name(model_name or settings.embedding_model)
        self._cache_dir = cache_dir or settings.fastembed_cache_path
        self._model: TextEmbedding | None = None
        self._load_lock = threading.Lock()

    def embed(self, text: str) -> list[float]:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._get_model()
        return [vector.tolist() for vector in model.embed(texts)]

    def _get_model(self) -> "TextEmbedding":
        if self._model is None:
            with self._load_lock:
                if self._model is None:
                    from fastembed import TextEmbedding

                    self._model = TextEmbedding(
                        model_name=self._model_name, cache_dir=self._cache_dir
                    )
        return self._model
