"""Adding the other parts of a retrieved event to the evidence. Experimental: not used by the reported systems.

Where it fits. A long event is stored as several log chunks (parts). Dense retrieval may return one part
without the others. This module was written to test, on the development captures, whether adding the sibling
parts of the top-ranked events helps (experiment E1 in docs/RETRIEVAL_IMPROVEMENT_LOG.md). It was not
adopted.

It changes neither the embeddings nor the index, and it reads no labels.
Terms are defined in docs/GLOSSARY.md.
"""
from collections.abc import Callable, Mapping, Sequence

from ..schemas import LogChunk


def parent_event_id(chunk_id: str) -> str:
    """The ID of the event a chunk belongs to: a part ID 'event:<key>:part:<n>' gives 'event:<key>'."""
    return chunk_id.partition(":part:")[0]


def sibling_candidates(ranked: Sequence[LogChunk], siblings: Mapping[str, Sequence[LogChunk]],
                       seed_count: int = 5) -> list[LogChunk]:
    """Reorder retrieved chunks so the top events come with all their parts.

    The result lists the first `seed_count` retrieved chunks (the seeds), then the sibling parts of the
    events those seeds belong to, in order of the seeds' rank and then part order, then the remaining
    retrieved chunks.

    A sibling gets no score: it is linked context and was not itself retrieved. Every chunk must belong to
    the same capture, and a chunk ID seen twice must carry the same text.
    """
    if seed_count < 1:
        raise ValueError("seed_count must be positive")
    if not ranked:
        return []
    # All chunks must come from the capture of the first retrieved chunk.
    capture = ranked[0].capture_id
    # Start with the seeds.
    candidates = list(ranked[:seed_count])
    visited = set()
    # Add the parts of each seed's event, once per event.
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
    # Then the rest of the retrieved chunks.
    candidates.extend(ranked[seed_count:])
    # Remove repeats, keeping the first position, and check capture and consistency on the way.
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
    # Chunk IDs and file paths are kept in the run's own records and never placed in text the model could
    # see.
    """Render the development experiments' evidence as "[Evidence 1]" blocks.

    This is a separate experimental renderer, not the reported systems' formatter:
    pipeline/prompt.format_context uses "[1]" and strips surrounding chunk whitespace.
    pack_context counts this renderer's actual output when applying the experiment's
    budget, so its token counts need not match those of the reported format. Only
    block numbers and chunk text are rendered; chunk IDs stay in the run records.
    """
    return "\n\n".join(f"[Evidence {i}]\n{chunk.text}" for i, chunk in enumerate(chunks, 1))


def pack_context(candidates: Sequence[LogChunk], count_tokens: Callable[[str], int],
                 budget: int) -> tuple[list[LogChunk], int, list[str]]:
    """Keep whole chunks, in order, while the rendered evidence fits a token budget.

    A chunk that does not fit is skipped and the walk continues; text is never truncated. The whole rendered
    evidence is counted, separators and special tokens included. Returns the chunks kept, their token count
    and the IDs skipped. Every setting compared in an experiment must use this same routine, tokenizer and
    budget.

    The reported systems use the equivalent routine in pipeline/prompt.pack_to_budget.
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
