"""The metric of the study: precision, recall and F1 over sets of technique IDs (proposal Section 4, Table 1).

For one query-capture pair, the system's answer and the capture's labels are each treated as a set of ATT&CK
technique IDs.
- Precision: the share of the answered techniques that are correct.
- Recall: the share of the correct techniques that were answered.
- F1: the harmonic mean of the two.

This file also holds the two match levels (D2), the bootstrap confidence interval (D3) and the score a
random answer would get.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

from typing import Iterable


def set_prf(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """Precision, recall and F1 for one query-capture pair, comparing IDs exactly.

    Conventions (see tests/test_metrics.py): precision is 0 when nothing was answered, and F1 is 0 when
    precision and recall are both 0.
    """
    # tp (true positives): the techniques that are both answered and correct.
    pred, gold = set(predicted), set(expected)
    tp = len(pred & gold)
    precision = tp / len(pred) if pred else 0.0
    recall = tp / len(gold) if gold else 0.0
    if precision + recall == 0:
        return 0.0, 0.0, 0.0
    return precision, recall, 2 * precision * recall / (precision + recall)


def parent(technique_id: str) -> str:
    """The parent technique of an ID: 'T1003.001' gives 'T1003'. A parent ID is returned unchanged."""
    return technique_id.split(".")[0]


def prf_subtechnique(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """The main match level (D2): exact sub-technique IDs, with one allowance.

    When a label names only the parent technique (for example T1003), a more specific answer in that family
    (T1003.001) counts as a match. Precision counts the answered techniques that match some label. Recall
    counts the labels matched by some answer.
    """
    pred, gold = set(predicted), set(expected)

    def match(p: str, g: str) -> bool:
        """True when answered ID p matches label g: the same ID, or g is a parent-only label and p is in its
        family.
        """
        return p == g or ("." not in g and parent(p) == g)

    # tp_p: answered techniques that match a label. tp_g: labels matched by an answer. They can differ,
    # because two specific answers can match one parent-only label.
    tp_p = sum(any(match(p, g) for g in gold) for p in pred)
    tp_g = sum(any(match(p, g) for p in pred) for g in gold)
    precision = tp_p / len(pred) if pred else 0.0
    recall = tp_g / len(gold) if gold else 0.0
    if precision + recall == 0:
        return 0.0, 0.0, 0.0
    return precision, recall, 2 * precision * recall / (precision + recall)


def prf_technique(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """The second match level (D2): every ID is reduced to its parent technique before comparing. It shows how
    much error is the right family and the wrong method.
    """
    return set_prf({parent(t) for t in predicted}, {parent(t) for t in expected})


def bootstrap_ci(values: list[float], resamples: int = 2000, seed: int = 5150,
                 alpha: float = 0.05) -> tuple[float, float]:
    """A 95% confidence interval for a mean, by the percentile bootstrap.

    The values are resampled with replacement many times, and the interval runs from the 2.5th to the 97.5th
    percentile of the resampled means. Under D3, pass one value per capture (the mean over that capture's
    queries), so that the capture is the resampled unit. The result is the same on every run with the same
    seed. A single value gives an interval of zero width.
    """
    import random

    if not values:
        return float("nan"), float("nan")
    # Draw `resamples` samples of the same size as the data, each with replacement, and sort their means.
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    # Read off the lower and upper percentiles.
    lo = means[int((alpha / 2) * resamples)]
    hi = means[min(resamples - 1, int((1 - alpha / 2) * resamples))]
    return lo, hi


def chance_f1(n_pool: int, n_true: int, k: int) -> float:
    """The F1 a random answer would get on average.

    The random answer picks k techniques from a pool of n_pool that contains n_true correct ones. With fixed
    set sizes, F1 equals 2j / (k + n_true) for j correct picks, so its average follows from the average
    number of correct picks, k x n_true / n_pool. IDs are compared exactly; the parent-only allowance of D2
    is ignored, which slightly understates chance where parent-only labels occur.
    """
    if n_pool <= 0 or n_true <= 0:
        return 0.0
    kk = min(k, n_pool)
    return 2 * (kk * n_true / n_pool) / (kk + n_true)
