"""
agents/reranker.py

Cross-encoder reranker with optional ONNX backend and CPU-optimized defaults.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import List, Protocol

import numpy as np
from langchain_core.documents import Document

from config import settings

logger = logging.getLogger(__name__)

_MODEL_NAME = settings.RERANKER_MODEL
_ONNX_PATH = settings.BASE_DIR / "models" / "bge-reranker-onnx"
_RERANK_DOC_CHARS = 512


class _RerankBackend(Protocol):
    def predict(self, pairs: list[tuple[str, str]], batch_size: int) -> np.ndarray: ...


class _CrossEncoderBackend:
    def __init__(self) -> None:
        from sentence_transformers import CrossEncoder

        logger.info("Loading reranker (CrossEncoder): %s", _MODEL_NAME)
        self._model = CrossEncoder(
            _MODEL_NAME,
            max_length=settings.RERANKER_MAX_LENGTH,
        )
        logger.info("Reranker CrossEncoder loaded.")

    def predict(self, pairs: list[tuple[str, str]], batch_size: int) -> np.ndarray:
        return self._model.predict(
            pairs,
            batch_size=batch_size,
            show_progress_bar=False,
        )


class _OnnxBackend:
    def __init__(self) -> None:
        from transformers import AutoTokenizer
        import onnxruntime as ort

        logger.info("Loading reranker (ONNX): %s", _ONNX_PATH)
        self._tokenizer = AutoTokenizer.from_pretrained(str(_ONNX_PATH))
        self._session = ort.InferenceSession(
            str(_ONNX_PATH / "model.onnx"),
            providers=["CPUExecutionProvider"],
        )
        logger.info("Reranker ONNX model loaded.")

    def predict(self, pairs: list[tuple[str, str]], batch_size: int) -> np.ndarray:
        scores: list[float] = []
        for i in range(0, len(pairs), batch_size):
            batch = pairs[i : i + batch_size]
            inputs = self._tokenizer(
                [q for q, _ in batch],
                [d for _, d in batch],
                padding=True,
                truncation=True,
                max_length=settings.RERANKER_MAX_LENGTH,
                return_tensors="np",
            )
            ort_inputs = {k: np.asarray(v) for k, v in inputs.items()}
            outputs = self._session.run(None, ort_inputs)
            logits = outputs[0]
            batch_scores = logits[:, 0] if logits.ndim > 1 else logits
            scores.extend(batch_scores.tolist())
        return np.array(scores, dtype=np.float32)


@lru_cache(maxsize=1)
def _load_backend() -> _RerankBackend:
    onnx_model = _ONNX_PATH / "model.onnx"
    if onnx_model.exists():
        try:
            return _OnnxBackend()
        except Exception:
            logger.exception("ONNX reranker load failed; falling back to CrossEncoder.")
    return _CrossEncoderBackend()


def _load_model():
    """Backward-compatible alias used by warmup."""
    return _load_backend()


class Reranker:
    """Wraps a cross-encoder (or ONNX) backend to rerank retrieved documents."""

    def __init__(self, model_name: str = _MODEL_NAME) -> None:
        self.model_name = model_name
        self._backend: _RerankBackend | None = None

    @property
    def model(self) -> _RerankBackend:
        if self._backend is None:
            self._backend = _load_backend()
        return self._backend

    def rerank(
        self,
        query: str,
        documents: List[Document],
        top_n: int = 5,
    ) -> List[Document]:
        if not documents:
            return []

        if len(documents) <= top_n:
            logger.debug(
                "Fewer documents (%d) than top_n (%d); skipping reranker.",
                len(documents),
                top_n,
            )
            return documents

        pairs = [
            (query, (doc.page_content or "")[:_RERANK_DOC_CHARS])
            for doc in documents
        ]

        try:
            raw_scores = self.model.predict(pairs, batch_size=64)
            scores: List[float] = raw_scores.tolist()
        except Exception:
            logger.exception("Reranker inference failed; returning original order.")
            return documents[:top_n]

        scored = sorted(zip(scores, documents), key=lambda x: x[0], reverse=True)

        results = []
        for score, doc in scored[:top_n]:
            new_meta = {**doc.metadata, "rerank_score": round(score, 4)}
            results.append(Document(page_content=doc.page_content, metadata=new_meta))

        logger.debug(
            "Reranker: %d → %d docs. Top score: %.4f",
            len(documents),
            len(results),
            scored[0][0],
        )
        return results
