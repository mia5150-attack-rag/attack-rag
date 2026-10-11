"""Workstream A: Data and labels."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from ..schemas import LogEvent


def parse_capture(path: Path, capture_id: str) -> Iterator[LogEvent]:
    """Yield LogEvents from one Mordor capture's log file (JSON lines).

    Reads ONLY the log file. Never read the sibling metadata YAML here: its title,
    description, tags, and attack_mappings are label-adjacent (see schemas.py LEAKAGE RULE).
    Preserve all fields and file order. Each yielded event corresponds to the same
    1-based source line (blank lines are rejected, rather than silently skipped).
    Common fields are copied as strings without timezone conversion. This pilot
    supports the trial's flat Windows records; other schemas need an explicit policy.
    """
    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, start=1):
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path}: line {line_number}: invalid JSON: {error.msg}"
                ) from error
            if not isinstance(raw, dict):
                raise ValueError(f"{path}: line {line_number}: expected a JSON object")
            yield LogEvent(
                capture_id=capture_id,
                raw=raw,
                timestamp=_string_field(raw, "TimeCreated"),
                log_source=_string_field(raw, "SourceName"),
                host=_string_field(raw, "Hostname"),
            )


def _string_field(raw: dict, key: str) -> str | None:
    value = raw.get(key)
    return value if isinstance(value, str) else None
