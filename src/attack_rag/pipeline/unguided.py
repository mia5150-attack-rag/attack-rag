"""The no-retrieval condition, called "unguided" in the code (proposal Section 4, Table 1; decision D12).

"No-retrieval: the model sees the query plus a random sample of events, with the same token budget as RAG."
This file is that condition. It is the comparison that tests the project's claim: if RAG scores higher, the
retrieved evidence helped, since model, quantization, prompt and amount of evidence are the same.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import random
import re
from typing import Callable, Iterable, Sequence

from ..ingest.chunk import chunk_events
from ..llm.base import LLMClient
from ..schemas import LogChunk, LogEvent, RetrievedChunk, TriageResult
from .attribute import parse_answer_items
from .prompt import format_context, pack_to_budget

# Finds the "Summary:" part of the model's answer, up to the "Techniques:" heading (the layout asked for in
# prompts/v0001.md).
_SUMMARY_RE = re.compile(
    r"^\s*summary\s*:\s*(.+?)(?=\n\s*techniques\s*:|\Z)",
    re.IGNORECASE | re.DOTALL | re.MULTILINE,
)


def _approx_tokens(text: str) -> int:
    """A rough token count (about four characters per token), used only when the model client has no tokenizer,
    as in tests.
    """
    return (len(text) + 3) // 4 if text else 0


def _extract_summary(model_output: str) -> str:
    """The model's summary sentence(s) as one line, or an empty string when the answer has no summary."""
    match = _SUMMARY_RE.search(model_output)
    return " ".join(match.group(1).split()) if match else ""


def _to_chunks(events_for_capture: Callable[[str], Iterable[LogEvent]],
               capture_ids: Sequence[str] | None) -> list[LogChunk]:
    """The log chunks of the given captures.

    events_for_capture returns a capture's events, either already as log chunks or as raw events that are
    formatted here. Every chunk is checked against the leakage rule (D4).
    """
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
    """The no-retrieval system. It has the same answer() call as RagPipeline, so the evaluation treats both
    alike.

    Design (D12, option A). The model sees the query plus a fixed-size random sample of the capture's
    events. The sample's token budget equals the RAG condition's budget, so the only difference between the
    two is how the evidence was chosen. Model, quantization, prompt and decoding settings are the same.

    Sampling: the capture's chunks are shuffled with `sample_seed`, then prompt.pack_to_budget keeps whole
    chunks in that order up to `token_budget`. The sample depends on the capture and the seed only, so every
    query on a capture sees the same events.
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
        # Count tokens with the model's own tokenizer when it has one, so the budget means the same in both
        # conditions.
        self._count_tokens = count_tokens or getattr(llm, "count_tokens", None) or _approx_tokens
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._samples: dict[tuple[str, ...], list[LogChunk]] = {}  # holds the last scope only

    def _sample_chunks(self, chunks: list[LogChunk]) -> list[LogChunk]:
        """Shuffle the chunks with the fixed seed and keep as many, in that order, as fit the token budget."""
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
        """Answer one query: take the capture's sample, build the prompt, call the model, read the answer."""
        # Step 1. The evidence: the capture's random sample (computed once per capture).
        selected = self._sample_for(capture_ids)
        # Step 2. Render the evidence and place it, with the query, into the prompt.
        evidence = format_context([RetrievedChunk(c, 0.0) for c in selected])
        rendered_prompt = self.prompt_text.format(query=query, evidence=evidence)

        # Step 3. Call the model.
        resp = self.llm.generate(
            rendered_prompt,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            seed=self.seed,
        )
        # Step 4. Read the (ID, name) items from the answer. They are checked later, at scoring time (D8).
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
