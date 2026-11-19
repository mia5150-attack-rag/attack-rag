"""Reading a raw capture file into events. Used in the two-day trial (proposal Section 4, trial run).

The full study reads cleaned events instead (ingest/clean.py, then ingest/chunk.py). This reader handles the
trial's flat Windows records.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from ..schemas import LogEvent


def parse_capture(path: Path, capture_id: str) -> Iterator[LogEvent]:
    """Yield one LogEvent per line of a Mordor capture's log file (one JSON record per line).

    It reads only the log file. The metadata file beside it holds the title, description, tags and ATT&CK
    mappings, which are label material and must not be read here (leakage rule, D4).

    All fields are kept, in file order. Event number n is line n of the file; a blank or malformed line
    raises an error instead of being skipped. The time, log source and host are copied as text, without
    time-zone conversion.
    """
    with path.open(encoding="utf-8-sig") as stream:
        # Lines are numbered from 1, so an error message points at the exact line.
        for line_number, line in enumerate(stream, start=1):
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path}: line {line_number}: invalid JSON: {error.msg}"
                ) from error
            # Each line must be one JSON object (a record with named fields).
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
    """The value of one field if it is text, otherwise None."""
    value = raw.get(key)
    return value if isinstance(value, str) else None
