"""What these tests check: splitting a long log chunk into parts that fit the embedding model, without losing
or changing text (ingest/token_split.py, D9). They run without the project's capture data, a model or a GPU.
"""
import pytest

from attack_rag.ingest.token_split import split_chunk
from attack_rag.schemas import LogChunk


def source(text):
    return LogChunk("capture:line:000075", "capture", text, {"event_id": 10})

def test_fitting_chunk_is_unchanged():
    chunk = source("EventID: 10\nTargetImage: lsass.exe")
    parts = split_chunk(chunk, len, 256)
    assert len(parts) == 1
    assert parts[0].chunk is chunk
    assert parts[0].prefix == ""

def test_long_field_preserves_unicode_whitespace_and_source_references():
    chunk = source("EventID: 10\nSourceProcessId: 4824\nCallTrace: " +
                   "dll.dll+abc|é🚀 \t" * 90 + "\nTargetImage: lsass.exe")
    parts = split_chunk(chunk, len, 160)
    assert len(parts) > 1
    assert "".join(part.chunk.text[len(part.prefix):] for part in parts) == chunk.text
    assert parts == split_chunk(chunk, len, 160)
    assert all(len(part.chunk.text) <= 160 for part in parts)
    assert any("Continuation field: CallTrace" in part.prefix for part in parts)
    assert all("SourceProcessId: 4824" in part.prefix for part in parts)
    assert parts[0].start == 0 and parts[-1].end == len(chunk.text)
    for index, part in enumerate(parts, 1):
        assert part.chunk.chunk_id == f"capture:line:000075:part:{index:03d}"
        assert part.chunk.metadata == chunk.metadata
        assert "capture" not in part.chunk.text
        part.chunk.validate()
    assert all(left.end == right.start for left, right in zip(parts, parts[1:]))

def test_special_token_budget_is_counted_and_context_overflow_fails():
    chunk = source("EventID: 10\nCallTrace: " + "x" * 400)
    parts = split_chunk(chunk, lambda text: len(text) + 2, 100)
    assert all(len(part.chunk.text) + 2 <= 100 for part in parts)
    with pytest.raises(ValueError, match="context"):
        split_chunk(source("SourceName: " + "x" * 200), len, 100)
    with pytest.raises(ValueError, match="positive"):
        split_chunk(chunk, len, 0)
