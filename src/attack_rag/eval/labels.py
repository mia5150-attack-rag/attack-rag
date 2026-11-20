"""Loader for the original capture labels.

Scoring reads the frozen answer files that the query builder wrote (scripts/score_run.py). This loader
supports counting labelled captures per technique (e.g. for the fine-tuning decision, D13) and loading
ground-truth CaptureLabel records from metadata YAML. Any code here reads ground truth, so it belongs
to the evaluation code alone (leakage rule, D4).
"""
from __future__ import annotations

from pathlib import Path

import yaml

from ..schemas import CaptureLabel


def normalise_technique(technique: str, sub_technique: str | None) -> str:
    """Join a technique and a sub-technique number into one ID: ('T1078', '004') gives 'T1078.004', and
    ('T1530', None) gives 'T1530'.
    """
    tech = str(technique).strip().upper()
    if not tech:
        raise ValueError("technique must be non-empty")
    if sub_technique is None:
        return tech
    sub = str(sub_technique).strip().lstrip(".")
    if not sub:
        return tech
    return f"{tech}.{sub}"


def load_capture_labels(metadata_dir: Path | str) -> dict[str, CaptureLabel]:
    """Read each capture's metadata file and return capture ID -> labels (the `attack_mappings` field)."""
    root = Path(metadata_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Metadata directory not found: {root}")

    labels: dict[str, CaptureLabel] = {}
    yaml_files = sorted(
        p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".yaml", ".yml"}
    )
    for path in yaml_files:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ValueError(f"{path}: expected YAML mapping")
        capture_id = str(data.get("id") or path.stem).strip()
        techniques: set[str] = set()
        tactics: set[str] = set()
        for mapping in data.get("attack_mappings") or []:
            if not isinstance(mapping, dict):
                continue
            tech = mapping.get("technique")
            if tech:
                techniques.add(normalise_technique(str(tech), mapping.get("sub-technique")))
            for tactic in mapping.get("tactics") or []:
                if tactic:
                    tactics.add(str(tactic).strip().upper())
        labels[capture_id] = CaptureLabel(
            capture_id=capture_id,
            techniques=frozenset(techniques),
            tactics=frozenset(tactics),
        )
    return labels
