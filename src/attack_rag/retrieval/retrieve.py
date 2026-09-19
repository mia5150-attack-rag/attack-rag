"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from typing import Sequence

from ..schemas import RetrievedChunk
from .embed import Embedder
from .store import VectorStore


def retrieve(query: str, embedder: Embedder, store: VectorStore, top_k: int,
             capture_ids: Sequence[str] | None = None) -> list[RetrievedChunk]:
    raise NotImplementedError
