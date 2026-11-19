"""Workstream B: Retrieval and generation."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable, Iterable, Sequence

from ..schemas import LogChunk, RetrievedChunk


def load_prompt(prompts_dir: str | Path, version: str) -> tuple[str, str]:
    """Return (prompt_text, sha256_hash) for prompts/<version>.md.

    Prompt files are append-only: never edit v0001, add v0002. The hash goes in the run manifest.
    """
    if not version or "/" in version or "\\" in version:
        raise ValueError(f"Invalid prompt version: {version!r}")
    path = Path(prompts_dir) / f"{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    text = path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text, digest


def format_context(chunks: Sequence[RetrievedChunk]) -> str:
    """Render retrieved chunks as numbered evidence blocks for the prompt.

    CONTAMINATION CONTROL: the output contains chunk text only. No capture_id, no chunk_id (it may
    embed the capture id), no dataset title, tags, or file paths. Use position numbers (1, 2, 3...)
    and keep the mapping to chunk ids in TriageResult.evidence_chunk_ids, which never enters a prompt.
    The no-retrieval arm reuses this function for its raw-event sample so both arms format evidence alike.
    """
    if not chunks:
        return ""
    blocks = [f"[{idx}]\n{item.chunk.text.strip()}" for idx, item in enumerate(chunks, start=1)]
    return "\n\n".join(blocks)


def pack_to_budget(chunks: Iterable[LogChunk], count_tokens: Callable[[str], int], budget: int,
                   slack: int = 8) -> list[LogChunk]:
    """Choose whole chunks, in the order given, whose rendered context fits a token budget.

    Both arms use this function (D12): the RAG arm passes chunks in rank order, the no-retrieval arm in
    seeded random order, so the arms differ only in how the order was produced. Rule: walk the chunks in
    order; add a chunk when format_context of the chunks chosen so far plus this one counts at most
    `budget` tokens; otherwise skip it and go on, so a large chunk does not end the packing. Text is
    never truncated. Empty chunks are skipped.

    Cost: each chunk's own text is counted once. The full rendered context is counted only for chunks
    that could fit, namely when (tokens used so far + the chunk's own tokens) is at most budget + slack.
    `slack` covers the difference between counting a chunk alone and counting it inside the rendered
    context. The walk stops once the context reaches the budget exactly. The returned context always
    satisfies the exact rule; the pre-filter can only cause a chunk that would have fitted by fewer than
    `slack` tokens' difference in counting to be skipped.
    """
    if budget < 1:
        raise ValueError("budget must be positive")
    selected: list[LogChunk] = []
    used = 0
    for chunk in chunks:
        if used >= budget:
            break
        chunk.validate()
        if not chunk.text.strip():
            continue
        if used + count_tokens(chunk.text) > budget + slack:
            continue
        total = count_tokens(format_context([RetrievedChunk(c, 0.0) for c in (*selected, chunk)]))
        if total <= budget:
            selected.append(chunk)
            used = total
    return selected
