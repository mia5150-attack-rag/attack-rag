"""Experimental context selection; no embedding/index changes or label access."""
from collections.abc import Callable, Mapping, Sequence

from ..schemas import LogChunk


def parent_event_id(chunk_id: str) -> str:
    return chunk_id.partition(":part:")[0]


def sibling_candidates(ranked: Sequence[LogChunk], siblings: Mapping[str, Sequence[LogChunk]],
                       seed_count: int = 5) -> list[LogChunk]:
    """Seeds first, then their siblings in parent-rank/part order, then dense tail.

    No score is assigned to a sibling: it is linked context, not a semantic hit.
    Scope checks apply even to duplicate IDs; malformed cross-capture groups fail.
    """
    if seed_count < 1:
        raise ValueError("seed_count must be positive")
    if not ranked:
        return []
    capture = ranked[0].capture_id
    candidates = list(ranked[:seed_count])
    visited = set()
    for seed in ranked[:seed_count]:
        parent = parent_event_id(seed.chunk_id)
        if parent in visited:
            continue
        visited.add(parent)
        group = siblings.get(parent, ())
        for chunk in group:
            if parent_event_id(chunk.chunk_id) != parent:
                raise ValueError("Sibling belongs to another event")
        candidates.extend(sorted(group, key=lambda chunk: chunk.chunk_id))
    candidates.extend(ranked[seed_count:])
    unique = {}
    for chunk in candidates:
        chunk.validate()
        if chunk.capture_id != capture or chunk.metadata.get("capture_id") != capture:
            raise ValueError("Cross-capture or mismatched context metadata")
        if chunk.chunk_id in unique and unique[chunk.chunk_id] != chunk:
            raise ValueError("Conflicting text/metadata for duplicate chunk ID")
        unique.setdefault(chunk.chunk_id, chunk)
    return list(unique.values())


def render_context(chunks: Sequence[LogChunk]) -> str:
    # Internal IDs/paths stay in the run sidecar, not in possible model context.
    return "\n\n".join(f"[Evidence {i}]\n{chunk.text}" for i, chunk in enumerate(chunks, 1))


def pack_context(candidates: Sequence[LogChunk], count_tokens: Callable[[str], int],
                 budget: int) -> tuple[list[LogChunk], int, list[str]]:
    """Greedy whole-chunk packing. Skip non-fitting chunks; never truncate text.

    Count the entire serialized context, including separators and special tokens.
    Both experimental arms must use this identical packer/tokenizer/budget.
    """
    if budget < 1:
        raise ValueError("budget must be positive")
    selected, skipped, seen = [], [], set()
    capture = candidates[0].capture_id if candidates else None
    for chunk in candidates:
        chunk.validate()
        if chunk.capture_id != capture or chunk.metadata.get("capture_id") != capture:
            raise ValueError("Cross-capture or mismatched context metadata")
        if chunk.chunk_id in seen:
            continue
        seen.add(chunk.chunk_id)
        if not chunk.text.strip():
            raise ValueError("Empty evidence text")
        if count_tokens(render_context([*selected, chunk])) <= budget:
            selected.append(chunk)
        else:
            skipped.append(chunk.chunk_id)
    tokens = count_tokens(render_context(selected)) if selected else 0
    return selected, tokens, skipped
