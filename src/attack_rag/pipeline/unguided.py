"""Workstream B: the no-retrieval arm (proposal claim: retrieval grounding vs unguided prompting)."""
from __future__ import annotations

import random
import re
from typing import Callable, Iterable, Sequence

from ..ingest.chunk import chunk_events
from ..llm.base import LLMClient
from ..schemas import LogChunk, LogEvent, RetrievedChunk, TriageResult
from .attribute import parse_answer_items
from .prompt import format_context, pack_to_budget

_SUMMARY_RE = re.compile(
    r"^\s*summary\s*:\s*(.+?)(?=\n\s*techniques\s*:|\Z)",
    re.IGNORECASE | re.DOTALL | re.MULTILINE,
)


def _approx_tokens(text: str) -> int:
    return (len(text) + 3) // 4 if text else 0


def _extract_summary(model_output: str) -> str:
    match = _SUMMARY_RE.search(model_output)
    return " ".join(match.group(1).split()) if match else ""


def _to_chunks(events_for_capture: Callable[[str], Iterable[LogEvent]],
               capture_ids: Sequence[str] | None) -> list[LogChunk]:
    """Convert raw or cleaned events for the requested captures into validated LogChunks."""
    if not capture_ids:
        return []
    chunks: list[LogChunk] = []
    for capture_id in capture_ids:
        raw_items = list(events_for_capture(capture_id))
        if not raw_items:
            continue
        if all(isinstance(item, LogChunk) for item in raw_items):
            for chunk in raw_items:
                chunk.validate()
                chunks.append(chunk)
        else:
            chunks.extend(chunk_events(raw_items))
    return chunks


class UnguidedPipeline:
    """Same call signature as RagPipeline.answer, so evaluation treats every system identically.

    Design (option A, adopted for the scaffold): the model sees the query plus a seeded, fixed-size
    sample of the capture's raw events. The sample's token budget equals the RAG arm's retrieved-context
    budget, so the only difference between the arms is how the evidence was chosen. Same model, same
    quantization, same prompt template, same decoding settings.

    Sampling policy: uniform random shuffle with `sample_seed`, followed by greedy whole-chunk
    packing under `format_context` up to `token_budget` (D12), by `prompt.pack_to_budget`, the same
    packer the RAG arm uses. The sample is the same for every question on a capture.
    """

    def __init__(self, llm: LLMClient, prompt_text: str,
                 events_for_capture: Callable[[str], Iterable[LogEvent]],
                 token_budget: int, sample_seed: int, seed: int,
                 *,
                 count_tokens: Callable[[str], int] | None = None,
                 max_tokens: int = 1024,
                 temperature: float = 0.0):
        if token_budget < 1:
            raise ValueError("token_budget must be positive")
        self.llm, self.prompt_text = llm, prompt_text
        self.events_for_capture = events_for_capture
        self.token_budget, self.sample_seed, self.seed = token_budget, sample_seed, seed
        self._count_tokens = count_tokens or getattr(llm, "count_tokens", None) or _approx_tokens
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._samples: dict[tuple[str, ...], list[LogChunk]] = {}  # holds the last scope only

    def _sample_chunks(self, chunks: list[LogChunk]) -> list[LogChunk]:
        if not chunks:
            return []
        candidates = list(chunks)
        random.Random(self.sample_seed).shuffle(candidates)
        return pack_to_budget(candidates, self._count_tokens, self.token_budget)

    def _sample_for(self, capture_ids: Sequence[str] | None) -> list[LogChunk]:
        """The sample depends on the capture scope and the seed only, never on the query, so it is
        computed once per scope and reused for that capture's other questions."""
        key = tuple(capture_ids or ())
        if key not in self._samples:
            self._samples = {key: self._sample_chunks(_to_chunks(self.events_for_capture, capture_ids))}
        return self._samples[key]

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """Sample raw events up to token_budget, format with prompt_text, call llm, and parse."""
        selected = self._sample_for(capture_ids)
        evidence = format_context([RetrievedChunk(c, 0.0) for c in selected])
        rendered_prompt = self.prompt_text.format(query=query, evidence=evidence)

        resp = self.llm.generate(
            rendered_prompt,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            seed=self.seed,
        )
        answer_items = parse_answer_items(resp.text)
        predicted = tuple(item.technique_id for item in answer_items if item.technique_id)

        return TriageResult(
            query=query,
            summary=_extract_summary(resp.text),
            predicted_techniques=predicted,
            evidence_chunk_ids=tuple(c.chunk_id for c in selected),
            raw_model_output=resp.text,
            system="unguided",
            answer_items=answer_items,
            usage=dict(resp.usage),
        )
