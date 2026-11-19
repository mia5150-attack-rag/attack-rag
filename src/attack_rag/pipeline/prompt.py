"""Building what the model reads: the prompt file, the rendered evidence, and the token budget.

Both model conditions (no-retrieval and RAG) use every function here, so they see the same prompt wording,
the same evidence layout and the same amount of evidence (D7, D12). They differ only in which log chunks are
passed in, and in what order.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable, Iterable, Sequence

from ..schemas import LogChunk, RetrievedChunk


def load_prompt(prompts_dir: str | Path, version: str) -> tuple[str, str]:
    """Read prompts/<version>.md and return its text with a SHA-256 hash of that text.

    Prompt files are never edited once used: a change is a new file (v0001, v0002, ...). The hash goes into
    the run manifest, so each result is tied to the exact prompt wording.
    """
    # Refuse a version that could point outside the prompts folder.
    if not version or "/" in version or "\\" in version:
        raise ValueError(f"Invalid prompt version: {version!r}")
    path = Path(prompts_dir) / f"{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    text = path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text, digest


def format_context(chunks: Sequence[RetrievedChunk]) -> str:
    """Render log chunks as numbered evidence blocks for the prompt.

    Contamination control (D15): the output holds chunk text only. It carries no capture ID, no chunk ID
    (which embeds the capture ID), no dataset title, tags or file paths. Blocks are numbered 1, 2, 3, and
    the link from those numbers back to chunk IDs is kept in TriageResult.evidence_chunk_ids, which never
    enters a prompt.
    """
    if not chunks:
        return ""
    blocks = [f"[{idx}]\n{item.chunk.text.strip()}" for idx, item in enumerate(chunks, start=1)]
    return "\n\n".join(blocks)


def pack_to_budget(chunks: Iterable[LogChunk], count_tokens: Callable[[str], int], budget: int,
                   slack: int = 8) -> list[LogChunk]:
    """Choose whole chunks, in the order given, whose rendered context fits a token budget.

    Both model conditions use this function (D12): RAG passes chunks in rank order, no-retrieval passes
    them in seeded random order, so the conditions differ only in how the order was produced. Rule: walk the chunks in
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
    # `used` is the exact token count of the evidence chosen so far, as rendered.
    selected: list[LogChunk] = []
    used = 0
    for chunk in chunks:
        # Stop once the budget is full: no further chunk can fit.
        if used >= budget:
            break
        chunk.validate()
        if not chunk.text.strip():
            continue
        # Quick test on the chunk alone. A chunk that clearly cannot fit is skipped without rendering.
        if used + count_tokens(chunk.text) > budget + slack:
            continue
        # Exact test: render the evidence with this chunk added and count it.
        total = count_tokens(format_context([RetrievedChunk(c, 0.0) for c in (*selected, chunk)]))
        if total <= budget:
            selected.append(chunk)
            used = total
    return selected
