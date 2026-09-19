"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from typing import Protocol, Sequence


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def build_embedder(embedding_cfg: dict) -> Embedder:
    """Config-driven factory. Candidates in the proposal: all-MiniLM-L6-v2, Qwen3-Embedding-0.6B."""
    raise NotImplementedError
