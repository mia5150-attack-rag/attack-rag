"""Workstream B: the no-retrieval arm (proposal claim: retrieval grounding vs unguided prompting)."""
from __future__ import annotations

from typing import Callable, Iterable, Sequence

from ..llm.base import LLMClient
from ..schemas import LogEvent, TriageResult


class UnguidedPipeline:
    """Same call signature as RagPipeline.answer, so evaluation treats every system identically.

    Design (option A, adopted for the scaffold): the model sees the query plus a seeded, fixed-size
    sample of the capture's raw events. The sample's token budget equals the RAG arm's retrieved-context
    budget, so the only difference between the arms is how the evidence was chosen. Same model, same
    quantization, same prompt template, same decoding settings.

    A query-only floor (option B) can be added later as a config switch if wanted.
    Open questions: how to sample (uniform random, head, stratified by event type) and how to handle
    captures far larger than the budget. Record the choice in docs/DECISIONS.md.
    """

    def __init__(self, llm: LLMClient, prompt_text: str,
                 events_for_capture: Callable[[str], Iterable[LogEvent]],
                 token_budget: int, sample_seed: int, seed: int):
        self.llm, self.prompt_text = llm, prompt_text
        self.events_for_capture = events_for_capture
        self.token_budget, self.sample_seed, self.seed = token_budget, sample_seed, seed

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        raise NotImplementedError
