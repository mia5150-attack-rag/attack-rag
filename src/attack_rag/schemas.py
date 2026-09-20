"""Shared data contracts. Every module talks to the others only through these types.

Changing anything in this file is an interface change: both team members review it.

LEAKAGE RULE
Mordor's ATT&CK labels are the ground truth for evaluation. Nothing derived from them
(technique, sub-technique, tactic, dataset title, description, tags, or a file path that
contains a tactic folder name) may reach the vector index or any prompt. LogChunk.validate()
enforces this for index metadata. Labels are read only by attack_rag.eval.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

# Only these keys may be stored as metadata alongside an embedded chunk.
ALLOWED_INDEX_METADATA = frozenset(
    {"capture_id", "log_source", "timestamp", "host", "event_id"}
)


@dataclass(frozen=True)
class LogEvent:
    """One parsed log record from a capture."""
    capture_id: str
    raw: Mapping[str, Any]
    timestamp: str | None = None
    log_source: str | None = None
    host: str | None = None


@dataclass(frozen=True)
class LogChunk:
    """The unit that is embedded and retrieved. Chunking policy is an open decision."""
    chunk_id: str
    capture_id: str
    text: str
    metadata: Mapping[str, str | int | float] = field(default_factory=dict)

    def validate(self) -> None:
        bad = set(self.metadata) - ALLOWED_INDEX_METADATA
        if bad:
            raise ValueError(
                f"Index metadata keys not allowed (possible label leakage): {sorted(bad)}"
            )


def validate_chunks(chunks) -> None:
    """Single call point for the leakage guard. Call before anything is written to the index."""
    for chunk in chunks:
        chunk.validate()


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: LogChunk
    score: float


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str
    usage: Mapping[str, int] = field(default_factory=dict)
    adapter: str | None = None            # LoRA/PEFT path, None for the frozen arm
    quantization: str | None = None       # must match across arms of a controlled comparison


@dataclass(frozen=True)
class TriageResult:
    query: str
    summary: str
    predicted_techniques: tuple[str, ...]      # normalised IDs, e.g. "T1078.004"
    evidence_chunk_ids: tuple[str, ...]
    raw_model_output: str
    run_id: str | None = None
    system: str = ""                       # "keyword", "unguided", "rag", "rag+tuned", ...


@dataclass(frozen=True)
class CaptureLabel:
    """Ground truth for one Mordor capture. Read only by the eval package."""
    capture_id: str
    techniques: frozenset[str]                 # normalised IDs
    tactics: frozenset[str] = frozenset()


@dataclass(frozen=True)
class EvalQuery:
    query_id: str
    text: str
    capture_ids: tuple[str, ...]               # retrieval scope for this query
    expected_techniques: frozenset[str]
    split: Literal["train", "dev", "test"]     # "train" is used only by the tuning arm, split by capture

    def __post_init__(self) -> None:
        if self.split not in ("train", "dev", "test"):
            raise ValueError(f"split must be train, dev, or test, got {self.split!r}")
