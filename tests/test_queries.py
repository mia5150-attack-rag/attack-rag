"""What these tests check: the builder of the evaluation queries: dealing wordings, choosing decoys, filling
placeholders and writing the answer keys (eval/queries.py, D30 to D33). They run without the project's
capture data, a model or a GPU.

Tests for the query builder on synthetic inputs (no capture files needed).
"""
import random
from collections import Counter

import pytest

from attack_rag.eval.queries import (ANCHOR_TYPES, QTYPES, CaptureInputs, Wording, build,
                                     build_check_set, choose_decoys, deal_wordings, event_overlap,
                                     event_words, render, words)

POOL = {"T1003.001", "T1003.002", "T1003.003", "T1021.002", "T1047", "T1218.005", "T1218.010", "T1033"}
FAM = {"T1003.001": "cred", "T1003.002": "cred", "T1003.003": "cred", "T1021.002": "remote", "T1047": "remote",
       "T1218.005": "proxy", "T1218.010": "proxy", "T1033": "disc", "T1003": "cred", "T1218": "proxy"}
NAMES = {t: f"Name {t}" for t in POOL | {"T1003", "T1218"}}


def wordings():
    out = []
    for use in ("advisory", "proactive"):
        for qt in QTYPES:
            for i in range(4):
                extra = " {candidates}" if use == "advisory" else ""
                out.append(Wording(f"{use[0]}{qt}{i}", use, qt, "", f"Q {use} {qt} {i} on {{host}}{extra}?", "short"))
    for qt in QTYPES:
        for at in ANCHOR_TYPES:
            for i in range(3):
                out.append(Wording(f"i{qt}{at}{i}", "incident", qt, at, f"Alert {{anchor}} on {{host}} {qt}?", "short"))
    return out


def cap(cid, labels, campaign=False):
    elig = tuple(sorted(POOL - set(labels)))
    anchors = {"user": "bob", "process": "process ID 7", "time": "10:00:00 UTC"} if campaign else {}
    return CaptureInputs(cid, "f", campaign, frozenset(labels), {"host": "H1", "time_window": "w", "log_sources": "s"},
                         elig, frozenset(), anchors)


def test_counts_and_anchor_balance():
    caps = [cap("A", {"T1003.001"}), cap("B", {"T1218"}), cap("C", {"T1003.001", "T1033"}, campaign=True)]
    q, g = build(caps, wordings(), POOL, FAM, NAMES, seed=1)
    per = Counter((x["capture_id"], x["use"]) for x in q)
    assert per[("A", "advisory")] == 3 and per[("A", "proactive")] == 3 and per[("A", "incident")] == 0
    assert per[("C", "incident")] == 6
    at = Counter(x["anchor_type"] for x in q if x["capture_id"] == "C" and x["use"] == "incident")
    assert at == {"user": 2, "process": 2, "time": 2}
    assert all("{" not in x["text"] for x in q)
    assert len(q) == len(g) and [x["query_id"] for x in q] == [x["query_id"] for x in g]


def test_candidates_contain_truth_and_valid_decoys():
    caps = [cap("A", {"T1003.001"}), cap("B", {"T1218"})]
    q, g = build(caps, wordings(), POOL, FAM, NAMES, seed=3)
    for x, y in zip(q, g):
        if x["use"] != "advisory":
            continue
        assert set(y["candidates_true"]) <= set(x["candidates"])
        decoys = set(x["candidates"]) - set(y["candidates_true"])
        assert 2 <= len(decoys) <= 5
        if x["capture_id"] == "B":   # parent-only label: no sub-technique of T1218 as decoy
            assert not any(d.startswith("T1218.") for d in decoys)
            assert y["candidates_true"] == ["T1218"]


def test_near_miss_included_when_available():
    rng = random.Random(0)
    for _ in range(50):
        d = choose_decoys({"T1003.001"}, sorted(POOL - {"T1003.001"}), FAM, rng)
        assert any(FAM[x] == "cred" for x in d)


def test_deal_is_even_and_deterministic():
    ws = [Wording(str(i), "proactive", "timeline", "", "x", "short") for i in range(4)]
    a = deal_wordings(ws, list("ABCDEFGH"), 1, seed=5)
    b = deal_wordings(ws, list("ABCDEFGH"), 1, seed=5)
    assert a == b
    assert set(Counter(v[0].wording_id for v in a.values()).values()) == {2}


def test_render_rejects_unfilled():
    with pytest.raises(ValueError):
        render("on {host} at {anchor}", {"host": "H"})


def check_wordings():
    out = [Wording(f"HA{i}", "advisory", qt, "", f"Check {{candidates}} on {{host}} {qt}", "hand-written")
           for i, qt in enumerate(QTYPES)]
    out += [Wording(f"HP{i}", "proactive", qt, "", f"Review {{host}} {qt}", "hand-written")
            for i, qt in enumerate(QTYPES)]
    out += [Wording(f"HI{qt}{at}", "incident", qt, at, f"Alert {{anchor}} on {{host}} {qt}", "hand-written")
            for qt in QTYPES for at in ANCHOR_TYPES]
    return out


def test_check_set_counts_pairing_and_balance():
    caps = [cap(c, {"T1003.001"}) for c in "ABCDEF"] + [cap(c, {"T1003.001", "T1033"}, campaign=True) for c in "XYZ"]
    q, _ = build(caps, wordings(), POOL, FAM, NAMES, seed=1)
    cq, cg = build_check_set(caps, [c.capture_id for c in caps], check_wordings(), q, NAMES, seed=1)
    per = Counter((x["capture_id"], x["use"]) for x in cq)
    assert all(per[(c, "advisory")] == 1 and per[(c, "proactive")] == 1 for c in "ABCDEFXYZ")
    assert all(per[(c, "incident")] == 3 for c in "XYZ") and not any(per[(c, "incident")] for c in "ABCDEF")
    for c in "XYZ":   # one incident query per question type, each anchor type once
        inc = [x for x in cq if x["capture_id"] == c and x["use"] == "incident"]
        assert sorted(x["qtype"] for x in inc) == sorted(QTYPES)
        assert sorted(x["anchor_type"] for x in inc) == sorted(ANCHOR_TYPES)
    # advisory candidates equal the main-set list for the same capture and question type
    main = {(x["capture_id"], x["qtype"]): x["candidates"] for x in q if x["use"] == "advisory"}
    for x, y in zip(cq, cg):
        if x["use"] == "advisory":
            assert x["candidates"] == main[(x["capture_id"], x["qtype"])]
            assert set(y["candidates_true"]) == set(y["labels"]) & POOL
    assert Counter(x["qtype"] for x in cq if x["use"] == "advisory") == {qt: 3 for qt in QTYPES}
    assert all("{" not in x["text"] for x in cq)
    assert cq == build_check_set(caps, [c.capture_id for c in caps], check_wordings(), q, NAMES, seed=1)[0]


def test_check_set_rejects_unknown_capture_and_duplicate_cell():
    caps = [cap("A", {"T1003.001"})]
    q, _ = build(caps, wordings(), POOL, FAM, NAMES, seed=1)
    with pytest.raises(ValueError):
        build_check_set(caps, ["NOPE"], check_wordings(), q, NAMES, seed=1)
    with pytest.raises(ValueError):
        build_check_set(caps, ["A"], check_wordings() + check_wordings()[:1], q, NAMES, seed=1)


def test_words_and_event_words():
    assert words("TargetImage C:\\Windows\\x.exe") >= {"target", "image", "windows", "exe"}
    ev = {"EventID": 10, "SourceImage": "C:\\tools\\dumper.exe", "Nested": {"GrantedAccess": "0x1010"}}
    assert {"event", "id", "10", "source", "image", "dumper", "exe", "granted", "access", "0x1010"} <= event_words(ev)


def test_event_overlap_exempts_slots_and_function_words():
    counts = {"memory": 2, "host7": 50, "evidence": 1, "the": 100}
    hits = event_overlap("Check the memory evidence on HOST7 now", "HOST7 3 May 2020", counts, n_events=100)
    assert [(w, k) for w, k, _ in hits] == [("evidence", 1), ("memory", 2)]
    assert hits[1][2] == pytest.approx(0.02)
    with pytest.raises(ValueError):
        event_overlap("x", "", counts, n_events=0)
