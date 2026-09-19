"""Workstream B: Retrieval and generation."""
from __future__ import annotations


def resolve_techniques(model_output: str) -> tuple[str, ...]:
    """Map model output to normalised ATT&CK IDs ("T1078.004").

    OPEN DECISION (from proposal): model emits IDs directly and this function parses and
    validates them against the ATT&CK ID list, OR the model emits free text and a separate
    lookup step resolves it. Record the choice in docs/DECISIONS.md.
    """
    raise NotImplementedError
