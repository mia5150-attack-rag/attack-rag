"""What these tests check: the experimental step that adds events of the same process to the evidence, and the
gained-and-lost comparison of evidence (experiment E2). They run without the project's capture data, a model
or a GPU.
"""
import pytest
from attack_rag.schemas import LogChunk
from attack_rag.retrieval.related_events import build_process_links, related_candidates, normalize_guid
from attack_rag.eval.retrieval_regression import compare_evidence

GUID = "39e4a257-d4ad-5f8c-3303-000000000700"
OTHER = "39e4a257-f131-5f8b-0c00-000000000700"


def row(key, host="HOST", capture="dev", **fields):
    return {"event_key": key, "capture_id": capture, "canonical": {"host": host}, "event": fields}


def chunk(key, part="", capture="dev"):
    return LogChunk("event:"+key+part, capture, "evidence", {"capture_id": capture})


def test_guid_normalization_and_invalid_values():
    assert normalize_guid("{"+GUID.upper()+"}") == GUID
    for value in (None, "not-a-guid", "00000000-0000-0000-0000-000000000000", 123):
        assert normalize_guid(value) is None


def test_same_host_source_guid_links_owner_guid_case_insensitively():
    records = [row("a", SourceProcessGUID="{"+GUID.upper()+"}"), row("b", host="host", ProcessGuid=GUID)]
    links = build_process_links(records, "dev")
    a,b = chunk("a"),chunk("b")
    assert related_candidates([a], {"event:a": [a], "event:b": [b]}, links) == [a,b]


def test_no_pid_target_or_parent_guid_fallback():
    records = [row("a", ProcessId=123, TargetProcessGUID=GUID, ParentProcessGuid=GUID)]
    assert build_process_links(records, "dev") == {}


def test_unrelated_source_not_joined_through_common_target():
    records = [row("a", SourceProcessGUID=GUID, TargetProcessGUID=OTHER),
               row("b", SourceProcessGUID="00000000-0000-0000-0000-000000000001", TargetProcessGUID=OTHER)]
    a,b = chunk("a"),chunk("b")
    assert related_candidates([a], {"event:a": [a], "event:b": [b]}, build_process_links(records,"dev")) == [a]


def test_cross_host_and_missing_guid_fall_back_to_siblings():
    a,b = chunk("a"),chunk("b")
    links=build_process_links([row("a",ProcessGuid=GUID),row("b",host="OTHER",ProcessGuid=GUID)],"dev")
    assert related_candidates([a], {"event:a":[a],"event:b":[b]}, links) == [a]
    assert related_candidates([a], {"event:a":[a]}, {}) == [a]


def test_lookup_rejects_out_of_scope_capture():
    with pytest.raises(ValueError, match="Out-of-scope"):
        build_process_links([row("a",capture="test",ProcessGuid=GUID)],"dev")


def test_related_limit_and_round_robin_parts():
    records=[row(k,ProcessGuid=GUID) for k in ("a","b","c","d")]
    a=chunk("a")
    groups={"event:a":[a],"event:b":[chunk("b",":part:001"),chunk("b",":part:002")],
            "event:c":[chunk("c")],"event:d":[chunk("d")]}
    result=related_candidates([a],groups,build_process_links(records,"dev"),max_related_events=2)
    assert [c.chunk_id for c in result] == ["event:a","event:b:part:001","event:c","event:b:part:002"]


def test_quality_comparison_detects_equal_count_swap_and_mixed_case():
    old={"reference_event_ids_hit":["a"],"reference_event_ids_complete":[],"evidence_probes":{"x":True,"y":False}}
    new={"reference_event_ids_hit":["b"],"reference_event_ids_complete":[],"evidence_probes":{"x":False,"y":True}}
    change=compare_evidence(old,new)
    assert change["has_gain"] and change["has_loss"]
    assert change["reference_event_ids_hit"] == {"gained":["b"],"lost":["a"]}
    assert change["probes"] == {"gained":["y"],"lost":["x"]}
