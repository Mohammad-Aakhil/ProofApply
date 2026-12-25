"""Embeddings turn text into a list of numbers so similar texts end up close together.

Real: fastembed with bge-small (small ONNX model, runs on CPU, no torch).
Offline stand-in: KeywordEmbeddings, a simple word-hash vector used by the
tests so they never need to download a model.
"""
import logging
import math
import re
import zlib
from functools import lru_cache

from langchain_core.embeddings import Embeddings

log = logging.getLogger(__name__)


class FastEmbedEmbeddings(Embeddings):
    def __init__(self, cache_dir: str):
        from fastembed import TextEmbedding  # imported here so tests do not load onnxruntime
        self.model = TextEmbedding("BAAI/bge-small-en-v1.5", cache_dir=cache_dir)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self.model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class KeywordEmbeddings(Embeddings):
    """Each word adds 1 to one of 256 slots (chosen by a stable hash)."""
    DIMS = 256

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.DIMS
        for word in re.findall(r"[a-z0-9+#]+", text.lower()):
            v[zlib.crc32(word.encode()) % self.DIMS] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


@lru_cache(maxsize=2)
def get_embeddings(kind: str, cache_dir: str) -> Embeddings:
    """Loaded once per process: loading the model takes a second or two."""
    if kind == "keyword":
        return KeywordEmbeddings()
    try:
        return FastEmbedEmbeddings(cache_dir)
    except Exception as exc:  # no model on disk and no internet
        log.warning("fastembed unavailable (%s); using keyword embeddings", exc)
        return KeywordEmbeddings()
