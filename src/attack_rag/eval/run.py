"""Workstream C: Baseline and evaluation."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence

from ..schemas import EvalQuery, TriageResult


class System(Protocol):
    def answer(self, query: str, capture_ids: Sequence[str] | None = None) -> TriageResult: ...


def run_evaluation(system: System, queries: Sequence[EvalQuery], run_dir: Path,
                   split: str = "dev", resume: bool = True, allow_test: bool = False) -> dict:
    """Run one system over one split and write results under run_dir.

    Resumable: append one JSON line per finished query to run_dir/outputs.jsonl, flush after each,
    and on restart skip query_ids already present. Colab and Kaggle sessions disconnect, and a run
    that cannot resume is a run lost. run_dir should sit on durable storage (config paths.storage_root).

    Guard: refuse split='test' unless allow_test=True, so the test set is used once per frozen
    configuration, after prompts and settings are fixed. Never pass the 'train' split to a system
    under evaluation.
    Also write: aggregate metrics with bootstrap intervals (eval.metrics), and a seeded sample of
    outputs for hand review (eval.controls).
    """
    raise NotImplementedError
