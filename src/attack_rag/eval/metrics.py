"""Workstream C: Baseline and evaluation."""
from __future__ import annotations

from typing import Iterable


def set_prf(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float, float]:
    """Precision, recall, F1 for one query, treating techniques as sets.

    Conventions to implement (see tests/test_metrics.py): precision is 0.0 when nothing is
    predicted; F1 is 0.0 when precision + recall is 0. Aggregation across queries (micro vs macro)
    is an open decision recorded in docs/DECISIONS.md.
    """
    raise NotImplementedError
