"""Tests for the query builder on synthetic inputs (no capture files needed)."""
import random
from collections import Counter

import pytest

from attack_rag.eval.queries import (ANCHOR_TYPES, QTYPES, CaptureInputs, Wording, build,
                                     choose_decoys, deal_wordings, render)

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
