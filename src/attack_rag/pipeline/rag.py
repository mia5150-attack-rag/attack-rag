"""Workstream B: Retrieval and generation. The orchestrator ties the stages together.

Method in use and the options for running and tuning it: docs/RAG_ARM.md.
"""
from __future__ import annotations

from typing import Callable, Sequence

from ..llm.base import LLMClient
from ..retrieval.embed import Embedder
from ..retrieval.retrieve import retrieve
from ..retrieval.store import VectorStore
from ..schemas import RetrievedChunk, TriageResult
from .attribute import parse_answer_items
from .prompt import format_context, pack_to_budget
from .unguided import _approx_tokens, _extract_summary

Retriever = Callable[[str, Sequence[str]], Sequence[RetrievedChunk]]


class RagPipeline:
    """query -> retrieve within the capture -> pack to the token budget -> prompt -> generate -> parse.

    Default retrieval is dense: the query is embedded and the `top_k` nearest parts of the capture are
    the candidates, in rank order. `retriever` replaces that step with any other method that returns
    ranked chunks for (query, capture_ids), for example a hybrid or sibling-context arm; the rest of the
    pipeline is unchanged, so methods are compared on equal terms.

    `token_budget` caps the rendered evidence, counted by `count_tokens` (the model's tokenizer when the
    client has one). Candidates are packed in rank order by prompt.pack_to_budget, the packer the
    no-retrieval arm uses with the same budget (D12). With token_budget None, all candidates are used.

    A capture scope is required. Searching the whole index would let evidence from other captures,
    test captures included, into the answer.
    """

    def __init__(self, embedder: Embedder | None, store: VectorStore | None, llm: LLMClient,
                 prompt_text: str, top_k: int, seed: int,
                 *,
                 token_budget: int | None = None,
                 count_tokens: Callable[[str], int] | None = None,
                 retriever: Retriever | None = None,
                 method: str = "dense",
                 max_tokens: int = 1024,
                 temperature: float = 0.0):
        if top_k < 1:
            raise ValueError("top_k must be positive")
        if token_budget is not None and token_budget < 1:
            raise ValueError("token_budget must be positive")
        if retriever is None and (embedder is None or store is None):
            raise ValueError("dense retrieval needs an embedder and a store")
        self.embedder, self.store, self.llm = embedder, store, llm
        self.prompt_text, self.top_k, self.seed = prompt_text, top_k, seed
        self.token_budget = token_budget
        self._count_tokens = count_tokens or getattr(llm, "count_tokens", None) or _approx_tokens
        self._retriever = retriever or self._dense
        self.method = method
        self.max_tokens, self.temperature = max_tokens, temperature

    def _dense(self, query: str, capture_ids: Sequence[str]) -> Sequence[RetrievedChunk]:
        return retrieve(query, self.embedder, self.store, self.top_k, capture_ids)

    def retrieve_context(self, query: str, capture_ids: Sequence[str]) -> list[RetrievedChunk]:
        """The evidence the model will see, in order. No model call."""
        hits = list(self._retriever(query, capture_ids))
        scope = set(capture_ids)
        if any(hit.chunk.capture_id not in scope for hit in hits):
            raise ValueError("retrieval returned a chunk from outside the query's capture scope")
        if len({hit.chunk.chunk_id for hit in hits}) != len(hits):
            raise ValueError("retrieval returned a chunk twice")
        if self.token_budget is None:
            return hits
        by_id = {hit.chunk.chunk_id: hit for hit in hits}
        packed = pack_to_budget([hit.chunk for hit in hits], self._count_tokens, self.token_budget)
        return [by_id[chunk.chunk_id] for chunk in packed]

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """Return TriageResult with system="rag" and answer_items filled. Capture ids never appear in the prompt text."""
        if not capture_ids:
            raise ValueError("the RAG arm needs a capture scope")
        context = self.retrieve_context(query, capture_ids)
        rendered_prompt = self.prompt_text.format(query=query, evidence=format_context(context))
        resp = self.llm.generate(rendered_prompt, max_tokens=self.max_tokens, temperature=self.temperature,
                                 seed=self.seed)
        answer_items = parse_answer_items(resp.text)
        return TriageResult(
            query=query,
            summary=_extract_summary(resp.text),
            predicted_techniques=tuple(item.technique_id for item in answer_items if item.technique_id),
            evidence_chunk_ids=tuple(hit.chunk.chunk_id for hit in context),
            raw_model_output=resp.text,
            system="rag",
            answer_items=answer_items,
            usage=dict(resp.usage),
        )
