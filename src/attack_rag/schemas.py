"""Shared data types: the forms in which events, log chunks, model answers, labels and queries pass between
modules.

Every module talks to the others only through these types. Changing anything in this file is an interface
change that the whole team reviews.

LEAKAGE RULE (proposal Section 5, risks; decision D4)
Mordor's ATT&CK labels are the ground truth for evaluation. Nothing derived from them (technique, sub-
technique, tactic, dataset title, description, tags, or a file path that contains a tactic folder name) may
reach the vector index or any prompt. LogChunk.validate() enforces this for index metadata. Labels are read
only by the evaluation code (attack_rag.eval).
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

# The only metadata that may be stored beside an embedded log chunk. Anything else is refused by
# LogChunk.validate(), which is how the leakage rule is enforced in code.
ALLOWED_INDEX_METADATA = frozenset(
    {"capture_id", "log_source", "timestamp", "host", "event_id"}
)


@dataclass(frozen=True)
class LogEvent:
    """One log record of a capture, as read from the dataset. `raw` holds all of its fields."""
    capture_id: str
    raw: Mapping[str, Any]
    timestamp: str | None = None
    log_source: str | None = None
    host: str | None = None


@dataclass(frozen=True)
class LogChunk:
    """A log chunk: the unit of text that is embedded and retrieved (proposal Section 3).

    `text` is what the model may see. `metadata` is stored beside the text in the index and is limited to
    the allowed keys. The chunking policy is recorded under decision D9.
    """
    chunk_id: str
    capture_id: str
    text: str
    metadata: Mapping[str, str | int | float] = field(default_factory=dict)

    def validate(self) -> None:
        """Raise an error if the metadata holds any key outside the allowed list (possible label leakage)."""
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
    """A log chunk returned by retrieval, with its similarity score."""
    chunk: LogChunk
    score: float


@dataclass(frozen=True)
class LLMResponse:
    """One answer from a model client: the text, the model that wrote it, and the token counts.

    `adapter` and `quantization` record how the model was loaded, because both must be controlled across
    conditions (D7, D17).
    """
    text: str
    model: str
    usage: Mapping[str, int] = field(default_factory=dict)
    adapter: str | None = None            # path of a LoRA/PEFT adapter; None for the frozen model
    quantization: str | None = None       # must be identical in every condition of a controlled comparison


@dataclass(frozen=True)
class AnswerItem:
    """One technique the model named, as read from its text and not yet checked (D8).

    Either field may be missing when the model left it out. The scoring code (eval/resolve.py) turns these
    items into the final set of technique IDs.
    """
    technique_id: str | None = None            # as written by the model, e.g. "T1003.001"
    name: str | None = None                    # as written, e.g. "OS Credential Dumping: LSASS Memory"

    def pair(self) -> tuple[str | None, str | None]:
        return (self.technique_id, self.name)


@dataclass(frozen=True)
class TriageResult:
    """The answer of one system to one query.

    It holds the model's text, the technique items read from it, and the IDs of the log chunks the model was
    shown. Scoring uses `answer_items` only. `evidence_chunk_ids` never enter a prompt; they let a reviewer
    trace a wrong answer to the evidence behind it.
    """
    query: str
    summary: str
    # D8: scoring does not read predicted_techniques. It reads answer_items and resolves them in
    # eval/resolve.py. This field holds the IDs exactly as the model wrote them (unchecked), or stays empty.
    predicted_techniques: tuple[str, ...]
    evidence_chunk_ids: tuple[str, ...]
    raw_model_output: str
    run_id: str | None = None
    system: str = ""                       # "keyword", "unguided", "rag", "rag+tuned", ...
    answer_items: tuple[AnswerItem, ...] = ()  # (ID, name) pairs from pipeline.attribute.parse_answer_items
    usage: Mapping[str, int] = field(default_factory=dict)  # LLMResponse.usage of the call, for compute accounting


@dataclass(frozen=True)
class CaptureLabel:
    """The ground truth of one capture: its ATT&CK technique IDs. Read only by the evaluation code."""
    capture_id: str
    techniques: frozenset[str]                 # normalised IDs
    tactics: frozenset[str] = frozenset()


@dataclass(frozen=True)
class EvalQuery:
    """One evaluation query with its expected techniques and its split.

    Kept from the first design. The evaluation runner (eval/run.py) reads the frozen query files directly
    and does not use this type.
    """
    query_id: str
    text: str
    capture_ids: tuple[str, ...]               # retrieval scope for this query
    expected_techniques: frozenset[str]
    split: Literal["train", "dev", "test"]     # "train" would be used only for fine-tuning; split by capture

    def __post_init__(self) -> None:
        if self.split not in ("train", "dev", "test"):
            raise ValueError(f"split must be train, dev, or test, got {self.split!r}")
