"""Token-bounded subdivision of existing event chunks; no model-specific imports."""
from dataclasses import dataclass, replace
from typing import Callable

from ..schemas import LogChunk


CONTEXT_FIELDS = (
    "TimeCreated", "Hostname", "SourceName", "EventID", "ProcessId", "ProcessID",
    "NewProcessId", "SourceProcessId", "TargetProcessId",
    "Image", "ProcessName", "NewProcessName", "SourceImage", "TargetImage",
)


@dataclass(frozen=True)
class ChunkPart:
    chunk: LogChunk
    # Character spans refer to the original formatted event, not the raw JSON.
    start: int
    end: int
    prefix: str = ""


def split_chunk(chunk: LogChunk, count_tokens: Callable[[str], int],
                max_tokens: int, context_token_budget: int | None = None) -> list[ChunkPart]:
    """Preserve fitting chunks; split oversized text into exact contiguous spans.

    count_tokens must include model special tokens and disable truncation. Context
    repeats event/source/process identifiers. Internal source IDs stay out of text.
    Raises when context leaves no room for evidence; never truncates or drops text.
    """
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    chunk.validate()
    if count_tokens(chunk.text) <= max_tokens:
        return [ChunkPart(chunk, 0, len(chunk.text))]
    lines = chunk.text.splitlines()
    context = "\n".join(line for line in lines
                        if line.partition(":")[0] in CONTEXT_FIELDS)
    if context_token_budget is not None:
        selected = []
        # Long image/path context must not prevent preserving its original evidence.
        for line in context.splitlines():
            candidate = "\n".join([*selected, line])
            if count_tokens(candidate) <= context_token_budget:
                selected.append(line)
        context = "\n".join(selected)
    base = f"Event context:\n{context}\n"
    parts = []
    start = 0
    while start < len(chunk.text):
        # A part beginning inside a field repeats that field's name as context.
        previous_newline = chunk.text.rfind("\n", 0, start)
        field_line = chunk.text[previous_newline + 1:].split("\n", 1)[0]
        field = field_line.partition(":")[0]
        continuation = f"Continuation field: {field}\n" if start > previous_newline + 1 else ""
        prefix = base + continuation + "Event evidence:\n"
        if count_tokens(prefix + chunk.text[start:start + 1]) > max_tokens:
            raise ValueError("Repeated event context leaves no room for evidence")
        # Find a fitting character prefix, then prefer the last whole-line boundary.
        low, high = start + 1, len(chunk.text)
        best = low
        while low <= high:
            end = (low + high) // 2
            if count_tokens(prefix + chunk.text[start:end]) <= max_tokens:
                best, low = end, end + 1
            else:
                high = end - 1
        boundary = chunk.text.rfind("\n", start, best)
        end = boundary + 1 if boundary >= start and best < len(chunk.text) else best
        # Tokenization is not strictly monotonic. Check the final boundary directly.
        while count_tokens(prefix + chunk.text[start:end]) > max_tokens:
            end -= 1
            if end <= start:
                raise ValueError("Unable to fit evidence under token limit")
        text = prefix + chunk.text[start:end]
        part_chunk = replace(chunk, chunk_id=f"{chunk.chunk_id}:part:{len(parts) + 1:03d}", text=text)
        part_chunk.validate()
        parts.append(ChunkPart(part_chunk, start, end, prefix))
        start = end
    # This verifies preservation independently of token sizes or field formatting.
    if "".join(part.chunk.text[len(part.prefix):] for part in parts) != chunk.text:
        raise ValueError("Split evidence failed exact reconstruction")
    return parts
