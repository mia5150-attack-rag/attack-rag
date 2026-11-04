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


def parent(technique_id: str) -> str:
    return technique_id.split(".")[0]


def prf_subtechnique(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """D2 main level: exact IDs, except that under a parent-only label a more specific answer in that
    family counts as a match. Precision counts predictions that match some label; recall counts labels
    matched by some prediction."""
    pred, gold = set(predicted), set(expected)

    def match(p: str, g: str) -> bool:
        return p == g or ("." not in g and parent(p) == g)

    tp_p = sum(any(match(p, g) for g in gold) for p in pred)
    tp_g = sum(any(match(p, g) for p in pred) for g in gold)
    precision = tp_p / len(pred) if pred else 0.0
    recall = tp_g / len(gold) if gold else 0.0
    if precision + recall == 0:
        return 0.0, 0.0, 0.0
    return precision, recall, 2 * precision * recall / (precision + recall)


def prf_technique(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """D2 second column: IDs reduced to their parent technique, then set P/R/F1."""
    return set_prf({parent(t) for t in predicted}, {parent(t) for t in expected})


def bootstrap_ci(values: list[float], resamples: int = 2000, seed: int = 5150,
                 alpha: float = 0.05) -> tuple[float, float]:
    """Percentile bootstrap interval for the mean of values, resampled with replacement.

    D3: pass one value per capture (the mean over that capture's queries), so the capture is the
    resampled unit. Deterministic given seed. One value gives a degenerate interval.
    """
    import random

    if not values:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    lo = means[int((alpha / 2) * resamples)]
    hi = means[min(resamples - 1, int((1 - alpha / 2) * resamples))]
    return lo, hi


def chance_f1(n_pool: int, n_true: int, k: int) -> float:
    """Expected set F1 of k techniques drawn at random from a pool of n_pool that holds n_true correct ones.

    With fixed set sizes F1 = 2j / (k' + n_true), linear in the hit count j, so its expectation uses the
    hypergeometric mean E[j] = k' n_true / n_pool, with k' = min(k, n_pool). Exact-ID matching (the D2
    parent-only rule is ignored, so this slightly understates chance where parent-only labels occur).
    """
    if n_pool <= 0 or n_true <= 0:
        return 0.0
    kk = min(k, n_pool)
    return 2 * (kk * n_true / n_pool) / (kk + n_true)
