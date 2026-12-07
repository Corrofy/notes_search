from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .db import get_chunks


class Encoder(Protocol):
    def encode(self, sentences: list[str], **kwargs: object) -> object: ...


@dataclass(frozen=True)
class SearchResult:
    path: str
    chunk_index: int
    content: str
    score: float


def _load_encoder() -> Encoder:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer("all-MiniLM-L6-v2")


def search_notes(
    query: str,
    connection: sqlite3.Connection,
    model: Encoder | None = None,
    *,
    limit: int = 10,
) -> list[SearchResult]:
    """Return the most similar indexed chunks for query."""
    if not query.strip():
        raise ValueError("Query must not be empty")
    if limit < 0:
        raise ValueError("Limit must not be negative")
    if limit == 0:
        return []

    chunks = get_chunks(connection)
    if not chunks:
        return []

    encoder = model if model is not None else _load_encoder()
    encoded = np.asarray(
        encoder.encode([query], convert_to_numpy=True, show_progress_bar=False),
        dtype=np.float32,
    )
    if encoded.ndim != 2 or encoded.shape[0] != 1 or encoded.shape[1] == 0:
        raise ValueError("Encoder must return one non-empty query embedding")
    query_vector = encoded[0]
    if not np.isfinite(query_vector).all():
        raise ValueError("Query embedding must contain only finite values")

    query_norm = float(np.linalg.norm(query_vector))
    if query_norm == 0:
        raise ValueError("Query embedding must have a non-zero norm")

    embeddings = np.stack([chunk.embedding for chunk in chunks])
    if embeddings.shape[1] != query_vector.size:
        raise ValueError("Query and stored embeddings must have the same dimensions")
    if not np.isfinite(embeddings).all():
        raise ValueError("Stored embeddings must contain only finite values")

    norms = np.linalg.norm(embeddings, axis=1)
    if np.any(norms == 0):
        raise ValueError("Stored embeddings must have non-zero norms")
    scores = (embeddings @ query_vector) / (norms * query_norm)

    ranked = sorted(range(len(chunks)), key=lambda index: float(scores[index]), reverse=True)
    return [
        SearchResult(
            path=chunks[index].path,
            chunk_index=chunks[index].chunk_index,
            content=chunks[index].content,
            score=float(scores[index]),
        )
        for index in ranked[:limit]
    ]
