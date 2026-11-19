"""What these tests check: that the answer items read from a model's text pass unchanged into answer
resolution, the step that builds the scored set of technique IDs (D8). They run without the project's
capture data, a model or a GPU.

D8 interface: AnswerItem and TriageResult.answer_items feed eval.resolve.resolve_answer unchanged.
"""
import json

from attack_rag.eval.resolve import load_catalogue, resolve_answer
from attack_rag.schemas import AnswerItem, TriageResult

from test_resolve import BUNDLE


def test_answer_item_pair_and_defaults():
    assert AnswerItem("T1003.001", "LSASS Memory").pair() == ("T1003.001", "LSASS Memory")
    assert AnswerItem().pair() == (None, None)


def test_triage_result_without_items_still_builds():
    r = TriageResult(query="q", summary="s", predicted_techniques=(), evidence_chunk_ids=(), raw_model_output="x")
    assert r.answer_items == ()


def test_items_flow_into_resolver(tmp_path):
    p = tmp_path / "b.json"
    p.write_text(json.dumps(BUNDLE), encoding="utf-8")
    cat = load_catalogue(p)
    r = TriageResult(query="q", summary="s", predicted_techniques=(), evidence_chunk_ids=(), raw_model_output="x",
                     answer_items=(AnswerItem("T1003.001", "OS Credential Dumping: LSASS Memory"),
                                   AnswerItem("T9999", "OS Credential Dumping"),
                                   AnswerItem(None, "nonsense")))
    res = resolve_answer([i.pair() for i in r.answer_items], cat)
    assert res.ids == ["T1003.001", "T1003"]
    assert res.kept_by_id == 1 and res.recovered_by_name == 1 and res.dropped == 1
    ids_only = resolve_answer([i.pair() for i in r.answer_items], cat, name_fallback=False)
    assert ids_only.ids == ["T1003.001"]
