"""What these tests check: the evidence-budget measurement (scripts/measure_evidence_budget.py) counts what a
token budget holds with the same packer as the model conditions, and its report shows pooled numbers only
(D12, D6). They run on the committed fixture events with a character-based counter: no tokenizer, no project data.
"""
import importlib.util
import sys
from pathlib import Path

from attack_rag.ingest.chunk import chunk_cleaned_event, read_cleaned_events

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("measure_budget", ROOT / "scripts/measure_evidence_budget.py")
module = importlib.util.module_from_spec(spec)
sys.modules["measure_budget"] = module
spec.loader.exec_module(module)

FIXTURE = ROOT / "tests/fixtures/cleaned_events_v1/cleaned_sample.jsonl"


def count(text):
    return (len(text) + 3) // 4


def chunks():
    return [chunk_cleaned_event(r) for r in read_cleaned_events(FIXTURE)]


def test_a_larger_budget_never_holds_fewer_events_and_stays_within_the_budget():
    result = module.measure_capture(chunks(), [50, 200, 100000], count, count, sample_events=100)
    kept = [result["budgets"][b]["events_kept"] for b in (50, 200, 100000)]
    assert kept == sorted(kept) and kept[-1] == result["events"] == len(chunks())
    assert all(result["budgets"][b]["events_tokens"] <= b for b in (50, 200, 100000))
    assert all(result["budgets"][b]["parts_tokens"] <= b for b in (50, 200, 100000))
    assert result["budgets"][100000]["parts_exhausted"] and len(result["part_tokens"]) >= len(result["event_tokens"])


def test_the_sample_is_seeded_and_limited():
    a = module.measure_capture(chunks(), [200], count, count, sample_events=3)
    b = module.measure_capture(chunks(), [200], count, count, sample_events=3)
    assert a == b and len(a["event_tokens"]) == 3


def test_report_is_pooled_and_names_no_capture_or_event():
    all_chunks = chunks()
    result = module.measure_capture(all_chunks, [200, 100000], count, count, sample_events=100)
    text = module.report([result, result], [200, 100000], prompt_tokens=250, question_tokens=[40, 60], top_k=5)
    assert "Captures: 2." in text and "sample too small" in text
    assert "candidate depth of 5 may limit" in text
    assert not any(c.capture_id in text or c.chunk_id in text for c in all_chunks)
    assert str(100000 + 250 + 60) in text


def test_pieces_larger_than_the_budget_are_counted_by_number_and_by_tokens():
    assert module.over_share([100, 100, 300, 500], 250) == "50.00"
    assert module.over_share([100, 100, 300, 500], 250, by_tokens=True) == "80.00"
    assert module.over_share([100], 250) == "0.00" and module.over_share([], 250) == "-"
    result = module.measure_capture(chunks(), [50], count, count, sample_events=100)
    assert "Larger than the budget" in module.report([result], [50], 250, [40])
