"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from typing import Protocol, Sequence

from ..schemas import LogChunk, RetrievedChunk


class VectorStore(Protocol):
    def add(self, chunks: Sequence[LogChunk], embeddings: Sequence[Sequence[float]]) -> None: ...

    def query(
        self,
        embedding: Sequence[float],
        top_k: int,
        capture_ids: Sequence[str] | None = None,
    ) -> list[RetrievedChunk]:
        """Filtering is allowed on ALLOWED_INDEX_METADATA keys only, never on technique."""
        ...


class ChromaStore:
    """add() must call attack_rag.schemas.validate_chunks(chunks) before writing anything.
    Chunking already validates, and this second check guards the index itself (leakage rule)."""

    def __init__(self, path: str, collection: str):
        raise NotImplementedError
