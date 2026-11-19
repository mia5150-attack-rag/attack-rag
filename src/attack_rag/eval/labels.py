"""Placeholder: a loader for the original capture labels. Not implemented.

The evaluation does not depend on it. Scoring reads the frozen answer files that the query builder wrote
(scripts/score_run.py). This loader would only be needed to count labelled captures per technique for the
fine-tuning decision (D13). Any code here would read ground truth, so it belongs to the evaluation code
alone (leakage rule, D4).
"""
from __future__ import annotations

from pathlib import Path

from ..schemas import CaptureLabel


def normalise_technique(technique: str, sub_technique: str | None) -> str:
    """Join a technique and a sub-technique number into one ID: ('T1078', '004') gives 'T1078.004', and
    ('T1530', None) gives 'T1530'. Not implemented.
    """
    raise NotImplementedError


def load_capture_labels(metadata_dir: Path) -> dict[str, CaptureLabel]:
    """Read each capture's metadata file and return capture ID -> labels (the `attack_mappings` field). Not
    implemented.
    """
    raise NotImplementedError
