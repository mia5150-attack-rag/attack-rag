"""Workstream A: Data and labels."""
from __future__ import annotations

from typing import Iterable, Iterator

from ..schemas import LogChunk, LogEvent


def chunk_events(events: Iterable[LogEvent]) -> Iterator[LogChunk]:
    """Turn events into embeddable chunks and call chunk.validate() on each.

    Open decision: one event per chunk, time-window grouping, or process-tree grouping.
    This choice strongly affects retrieval quality and index size; decide after the dataset audit.
    """
    raise NotImplementedError
