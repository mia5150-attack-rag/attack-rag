"""Workstream C: Baseline and evaluation."""
from __future__ import annotations

from typing import Iterable


def set_prf(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """Precision, recall, F1 for one query, treating techniques as sets.

    Conventions to implement (see tests/test_metrics.py): precision is 0.0 when nothing is
    predicted; F1 is 0.0 when precision + recall is 0. Aggregation across queries (micro vs macro)
    is an open decision recorded in docs/DECISIONS.md.
    """
    pred, gold = set(predicted), set(expected)
    tp = len(pred & gold)
    precision = tp / len(pred) if pred else 0.0
    recall = tp / len(gold) if gold else 0.0
    if precision + recall == 0:
        return 0.0, 0.0, 0.0
    return precision, recall, 2 * precision * recall / (precision + recall)


def bootstrap_ci(per_query_scores: list[float], resamples: int = 1000, seed: int = 42,
                 alpha: float = 0.05) -> tuple[float, float]:
    """Percentile bootstrap confidence interval for the mean of per-query scores.

    Resample queries with replacement. The handbook rubric rewards variation across runs and seeds,
    and a bootstrap over queries is the cheapest defensible interval. Deterministic given seed.
    Open decision: whether resampling should be by query or by capture (queries on one capture are
    not independent). Record in docs/DECISIONS.md.
    """
    raise NotImplementedError
