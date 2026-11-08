"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from ..schemas import AnswerItem


def parse_answer_items(model_output: str) -> tuple[AnswerItem, ...]:
    """Extract the (technique ID, technique name) pairs from the model's text.

    D8 (proposed 2026-11-08): this function only extracts. It does not check IDs against ATT&CK, map revoked
    IDs or look names up; eval/resolve.py does that at scoring time, identically for every arm (D7, D12).
    Keep exactly what the model wrote, including a missing ID or a missing name (None). Do not import from
    attack_rag.eval here (the eval package is the only reader of labels).

    The output syntax (lines or JSON) and the prompt wording that asks for it are yours to choose. Record the
    syntax in docs/DECISIONS.md. A text with no parsable item returns an empty tuple.
    """
    raise NotImplementedError
