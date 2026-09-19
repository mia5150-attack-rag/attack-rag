"""Workstream C: Baseline and evaluation."""
from __future__ import annotations

from typing import Protocol, Sequence

from ..schemas import EvalQuery, TriageResult


class System(Protocol):
    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult: ...


def run_evaluation(system: System, queries: Sequence[EvalQuery], split: str = "dev") -> dict:
    """Run one system over one split, write per-query outputs and aggregate metrics to the run dir.

    Guard: refuse split='test' unless the caller passes an explicit flag, so the test set is
    used once, after prompts and configuration are frozen.
    """
    raise NotImplementedError
