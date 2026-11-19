"""What these tests check: the keyword baseline (baseline/keyword.py, D18): technique profiles, scoring of a
capture, and the top-k answer. They run without the project's capture data, a model or a GPU.
"""
import pytest

from attack_rag.baseline.keyword import BEST, WHOLE, KeywordIndex, predict, tokens
from attack_rag.eval.metrics import bootstrap_ci, prf_subtechnique, prf_technique

PROFILES = {
    "T1003.001": "LSASS Memory. Adversaries dump lsass process memory with comsvcs minidump.",
    "T1021.002": "SMB Admin Shares. Adversaries use admin shares over smb to move laterally.",
    "T1047": "Windows Management Instrumentation. Adversaries use wmi wmic to execute commands.",
}


def test_tokens_drop_stopwords_and_short():
    assert tokens("The LSASS dump of a process") == ["lsass", "dump", "process"]


def test_whole_capture_ranks_matching_technique_first():
    idx = KeywordIndex(PROFILES)
    events = [{"Image": "rundll32.exe", "CommandLine": "comsvcs.dll MiniDump lsass"}, {"EventID": 4624}]
    s = idx.score_capture(events)
    assert predict(s[WHOLE], idx.ids, 1) == ["T1003.001"]
    assert predict(s[BEST], idx.ids, 1) == ["T1003.001"]


def test_best_event_is_max_over_events():
    idx = KeywordIndex(PROFILES)
    one = idx.score_capture([{"x": "wmic wmi"}])[BEST]
    both = idx.score_capture([{"x": "wmic wmi"}, {"x": "smb shares"}, {"x": "wmic wmi"}])[BEST]
    assert both["T1047"] == pytest.approx(one["T1047"])
    assert both["T1021.002"] > 0


def test_predict_restricts_to_pool_and_breaks_ties_by_id():
    scores = {"T2": 0.5, "T1": 0.5, "T3": 0.9}
    assert predict(scores, ["T1", "T2"], 1) == ["T1"]
    assert predict(scores, ["T9", "T1"], 2) == ["T1", "T9"]


def test_prf_subtechnique_parent_only_label():
    assert prf_subtechnique(["T1003.001"], ["T1003"]) == pytest.approx((1.0, 1.0, 1.0))
    assert prf_subtechnique(["T1003.002"], ["T1003.001"]) == (0.0, 0.0, 0.0)
    p, r, f = prf_subtechnique(["T1003.001", "T1047", "T1021.002"], ["T1003.001"])
    assert (p, r, f) == pytest.approx((1 / 3, 1.0, 0.5))


def test_prf_technique_reduces_to_parent():
    assert prf_technique(["T1003.002"], ["T1003.001"]) == pytest.approx((1.0, 1.0, 1.0))


def test_bootstrap_deterministic_and_brackets_mean():
    vals = [0.0, 0.5, 1.0, 0.25, 0.75]
    lo, hi = bootstrap_ci(vals)
    assert (lo, hi) == bootstrap_ci(vals)
    assert lo <= sum(vals) / len(vals) <= hi
    assert bootstrap_ci([0.4]) == (0.4, 0.4)


def test_chance_f1():
    from attack_rag.eval.metrics import chance_f1
    assert chance_f1(3, 1, 3) == pytest.approx(0.5)          # all candidates picked
    assert chance_f1(5, 1, 3) == pytest.approx(2 * 0.6 / 4)   # E[hits] = 3/5
    assert chance_f1(10, 2, 20) == pytest.approx(2 * 2 / 12)  # k capped at the pool size
