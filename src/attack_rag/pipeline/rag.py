"""Workstream B: Retrieval and generation. The orchestrator ties the stages together."""
from __future__ import annotations

from typing import Sequence

from ..llm.base import LLMClient
from ..retrieval.embed import Embedder
from ..retrieval.store import VectorStore
from ..schemas import TriageResult


class RagPipeline:
    def __init__(self, embedder: Embedder, store: VectorStore, llm: LLMClient,
                 prompt_text: str, top_k: int, seed: int):
        self.embedder, self.store, self.llm = embedder, store, llm
        self.prompt_text, self.top_k, self.seed = prompt_text, top_k, seed

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """query -> embed -> retrieve -> format_context -> llm.generate -> parse_answer_items.

        Return TriageResult with system="rag" and answer_items filled. Capture ids never appear in the prompt text."""
        raise NotImplementedError
