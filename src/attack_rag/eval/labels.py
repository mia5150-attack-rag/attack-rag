"""Workstream C: Baseline and evaluation. The ONLY module that may read ground truth."""
from __future__ import annotations

from pathlib import Path

from ..schemas import CaptureLabel


def normalise_technique(technique: str, sub_technique: str | None) -> str:
    """('T1078', '004') -> 'T1078.004'; ('T1530', None) -> 'T1530'."""
    raise NotImplementedError


def load_capture_labels(metadata_dir: Path) -> dict[str, CaptureLabel]:
    """Parse each capture's metadata YAML `attack_mappings` into CaptureLabel objects."""
    raise NotImplementedError
