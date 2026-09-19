"""Hand-computed targets for eval.metrics.set_prf. These are marked xfail until the function
is implemented; once it is, they should pass (XPASS) and the marker should be removed."""
import pytest

from attack_rag.eval.metrics import set_prf

pending = pytest.mark.xfail(raises=NotImplementedError, strict=False,
                            reason="set_prf not implemented yet")


@pending
def test_partial_overlap():
    p, r, f1 = set_prf({"T1078", "T1530", "T1003"}, {"T1078", "T1530", "T1059"})
    assert (p, r, f1) == pytest.approx((2 / 3, 2 / 3, 2 / 3))


@pending
def test_exact_match():
    assert set_prf({"T1078.004"}, {"T1078.004"}) == pytest.approx((1.0, 1.0, 1.0))


@pending
def test_no_predictions_scores_zero():
    assert set_prf(set(), {"T1078"}) == (0.0, 0.0, 0.0)


@pending
def test_no_overlap_scores_zero():
    assert set_prf({"T1059"}, {"T1078"}) == (0.0, 0.0, 0.0)
