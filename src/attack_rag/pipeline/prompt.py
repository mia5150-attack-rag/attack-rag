"""Workstream B: Retrieval and generation."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Sequence

from ..schemas import RetrievedChunk


def load_prompt(prompts_dir: str | Path, version: str) -> tuple[str, str]:
    """Return (prompt_text, sha256_hash) for prompts/<version>.md.

    Prompt files are append-only: never edit v0001, add v0002. The hash goes in the run manifest.
    """
    if not version or "/" in version or "\\" in version:
        raise ValueError(f"Invalid prompt version: {version!r}")
    path = Path(prompts_dir) / f"{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    text = path.read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text, digest


def format_context(chunks: Sequence[RetrievedChunk]) -> str:
    """Render retrieved chunks as numbered evidence blocks for the prompt.

    CONTAMINATION CONTROL: the output contains chunk text only. No capture_id, no chunk_id (it may
    embed the capture id), no dataset title, tags, or file paths. Use position numbers (1, 2, 3...)
    and keep the mapping to chunk ids in TriageResult.evidence_chunk_ids, which never enters a prompt.
    The no-retrieval arm reuses this function for its raw-event sample so both arms format evidence alike.
    """
    if not chunks:
        return ""
    blocks = [f"[{idx}]\n{item.chunk.text.strip()}" for idx, item in enumerate(chunks, start=1)]
    return "\n\n".join(blocks)
