"""Workstream A: Data and labels."""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from ..schemas import LogEvent


def parse_capture(path: Path, capture_id: str) -> Iterator[LogEvent]:
    """Yield LogEvents from one Mordor capture's log file (JSON lines).

    Reads ONLY the log file. Never read the sibling metadata YAML here: its title,
    description, tags, and attack_mappings are label-adjacent (see schemas.py LEAKAGE RULE).
    Open questions: which fields to normalise (timestamp, host, log source), how to handle
    malformed lines, and whether to drop noisy event types.
    """
    raise NotImplementedError
