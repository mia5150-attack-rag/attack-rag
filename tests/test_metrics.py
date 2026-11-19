"""What these tests check: the study's metric, precision, recall and F1 over sets of technique IDs, against
values worked out by hand (eval/metrics.py). They run without the project's capture data, a model or a GPU.

Hand-computed targets for eval.metrics.set_prf.
"""
import pytest

from attack_rag.eval.metrics import set_prf


def test_partial_overlap():
    p, r, f1 = set_prf({"T1078", "T1530", "T1003"}, {"T1078", "T1530", "T1059"})
    assert (p, r, f1) == pytest.approx((2 / 3, 2 / 3, 2 / 3))


def test_exact_match():
    assert set_prf({"T1078.004"}, {"T1078.004"}) == pytest.approx((1.0, 1.0, 1.0))


def test_no_predictions_scores_zero():
    assert set_prf(set(), {"T1078"}) == (0.0, 0.0, 0.0)


def test_no_overlap_scores_zero():
    assert set_prf({"T1059"}, {"T1078"}) == (0.0, 0.0, 0.0)
