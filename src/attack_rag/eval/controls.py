"""Workstream C: sanity controls. A pipeline that looks too good is usually wrong (handbook, 'How projects fail')."""
from __future__ import annotations

from typing import Mapping, Sequence

from ..schemas import EvalQuery, TriageResult


def shuffle_labels(queries: Sequence[EvalQuery], seed: int) -> list[EvalQuery]:
    """Return copies of the queries with expected_techniques permuted across queries (seeded).

    Scoring the SAME system outputs against shuffled labels must collapse precision, recall, and F1.
    If it does not, the evaluation is leaking or broken. Run this control on every system before
    trusting its numbers.
    """
    raise NotImplementedError


def sample_for_review(results: Sequence[TriageResult], n: int, seed: int) -> list[TriageResult]:
    """Pick n results with a fixed seed for reading by hand (config: evaluation.hand_review_sample).
    Record what was read and what was found in the run directory."""
    raise NotImplementedError
