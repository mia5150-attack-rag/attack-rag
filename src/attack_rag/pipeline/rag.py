"""The RAG condition: retrieval-augmented generation (proposal Section 3; decisions D12, D38).

"A query is embedded, used to retrieve the top-k matching log chunks from a Chroma vector store, and
combined with those chunks into a prompt that the model uses to generate a technique-mapped triage summary."
This file ties those steps together.

The method in use and the options for running and tuning it are in docs/RAG_ARM.md.
Terms are defined in docs/GLOSSARY.md.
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

# A retrieval method: given the query text and the captures to search, it returns ranked log chunks.
Retriever = Callable[[str, Sequence[str]], Sequence[RetrievedChunk]]


class RagPipeline:
    """query -> retrieve within the capture -> pack to the token budget -> prompt -> generate -> parse.

    Default retrieval is dense: the query is embedded and the `top_k` nearest parts of the capture are
    the candidates, in rank order. `retriever` replaces that step with any other method that returns
    ranked chunks for (query, capture_ids), for example a hybrid or sibling-context method; the rest of the
    pipeline is unchanged, so methods are compared on equal terms.

    `token_budget` caps the rendered evidence, counted by `count_tokens` (the model's tokenizer when the
    client has one). Candidates are packed in rank order by prompt.pack_to_budget, the routine the
    no-retrieval condition uses with the same budget (D12). With token_budget None, all candidates are used.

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
        # Dense retrieval needs the embedding model and the vector store. A custom retriever brings its own.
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
        """Dense retrieval: the top_k chunks whose vectors are closest to the query's vector, within the given
        captures.
        """
        return retrieve(query, self.embedder, self.store, self.top_k, capture_ids)

    def retrieve_context(self, query: str, capture_ids: Sequence[str]) -> list[RetrievedChunk]:
        """The evidence the model will see, in order. No model call."""
        # Step 1. Retrieve the candidates.
        hits = list(self._retriever(query, capture_ids))
        # Step 2. Safety checks: every chunk must come from the query's own capture, and none may appear
        # twice.
        scope = set(capture_ids)
        if any(hit.chunk.capture_id not in scope for hit in hits):
            raise ValueError("retrieval returned a chunk from outside the query's capture scope")
        if len({hit.chunk.chunk_id for hit in hits}) != len(hits):
            raise ValueError("retrieval returned a chunk twice")
        # Step 3. Keep the candidates, in rank order, that fit the token budget.
        if self.token_budget is None:
            return hits
        by_id = {hit.chunk.chunk_id: hit for hit in hits}
        packed = pack_to_budget([hit.chunk for hit in hits], self._count_tokens, self.token_budget)
        return [by_id[chunk.chunk_id] for chunk in packed]

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """Answer one query: retrieve, build the prompt, call the model, read the answer.

        Capture IDs never appear in the prompt text."""
        if not capture_ids:
            raise ValueError("the RAG arm needs a capture scope")
        # The evidence, then the prompt, then the model call, then reading the answer: the same last three
        # steps as the no-retrieval condition.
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
