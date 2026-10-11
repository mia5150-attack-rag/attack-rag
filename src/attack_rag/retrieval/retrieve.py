"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from typing import Sequence

from ..schemas import RetrievedChunk
from .embed import Embedder
from .store import VectorStore


def retrieve(query: str, embedder: Embedder, store: VectorStore, top_k: int,
             capture_ids: Sequence[str] | None = None) -> list[RetrievedChunk]:
    if not query.strip():
        raise ValueError("Query must be nonempty")
    if top_k <= 0:
        raise ValueError("top_k must be positive")
    return store.query(embedder.embed([query])[0], top_k, capture_ids=capture_ids)
