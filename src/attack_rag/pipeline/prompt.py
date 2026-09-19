"""Workstream B: Retrieval and generation."""
from __future__ import annotations

from pathlib import Path


def load_prompt(prompts_dir: str | Path, version: str) -> tuple[str, str]:
    """Return (prompt_text, sha256_hash) for prompts/<version>.md.

    Prompt files are append-only: never edit v0001, add v0002. The hash goes in the run manifest.
    """
    raise NotImplementedError
