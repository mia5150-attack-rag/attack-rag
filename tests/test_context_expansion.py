"""What these tests check: the experimental step that adds the other parts of a retrieved event to the
evidence, and the token-budget packing used in the experiments (retrieval/context_expansion.py). They run
without the project's capture data, a model or a GPU.
"""
import pytest
from attack_rag.schemas import LogChunk
from attack_rag.retrieval.context_expansion import sibling_candidates, pack_context, render_context


def chunk(key, text="evidence", capture="dev"):
    return LogChunk(key, capture, text, {"capture_id": capture})


def test_seeds_then_siblings_then_tail_without_duplicates():
    first = chunk("event:a:part:002")
    sibling = chunk("event:a:part:001")
    tail = chunk("event:b")
    result = sibling_candidates([first, tail], {"event:a": [first, sibling]}, seed_count=1)
    assert [c.chunk_id for c in result] == [first.chunk_id, sibling.chunk_id, tail.chunk_id]


def test_whole_event_is_not_duplicated():
    first = chunk("event:a")
    assert sibling_candidates([first], {"event:a": [first]}) == [first]


def test_cross_capture_sibling_is_rejected():
    with pytest.raises(ValueError, match="Cross-capture"):
        sibling_candidates([chunk("event:a:part:001")], {"event:a": [chunk("event:a:part:002", capture="test")]})


def test_unrelated_sibling_is_rejected():
    with pytest.raises(ValueError, match="another event"):
        sibling_candidates([chunk("event:a")], {"event:a": [chunk("event:b")]})


def test_budget_counts_headers_and_preserves_whole_text():
    a, b = chunk("event:a", "abc"), chunk("event:b", "def")
    budget = len(render_context([a]))
    selected, tokens, skipped = pack_context([a, a, b], len, budget)
    assert selected == [a] and tokens == budget and skipped == [b.chunk_id]
    assert selected[0].text == "abc"


def test_oversized_chunk_skipped_without_truncation_and_later_chunk_fits():
    a, b = chunk("event:a", "x" * 100), chunk("event:b", "short")
    selected, tokens, skipped = pack_context([a, b], len, 30)
    assert selected == [b] and tokens <= 30 and skipped == [a.chunk_id]


def test_invalid_budget_and_seed_count():
    with pytest.raises(ValueError):
        pack_context([], len, 0)
    with pytest.raises(ValueError):
        sibling_candidates([], {}, seed_count=0)


def test_context_does_not_render_internal_ids():
    assert "event:secret" not in render_context([chunk("event:secret")])
