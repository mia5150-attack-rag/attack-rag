"""Workstream C: Baseline and evaluation."""
from __future__ import annotations

from typing import Sequence

from ..schemas import TriageResult


class KeywordBaseline:
    """Same call signature as RagPipeline.answer so eval treats every system identically.

    Open decision: keyword matching against ATT&CK technique descriptions/names, or a simple
    classifier trained on dev captures only. Pick whichever a reviewer would accept as a fair baseline.
    """

    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult:
        """Return TriageResult with system="keyword". Needs no GPU, so it is the system the two-day
        trial runs first (see notebooks/trial/README.md)."""
        raise NotImplementedError
