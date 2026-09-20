"""Response cache. Saves every model response to disk so reruns and re-analysis cost no GPU time or API money.

The key covers everything that can change an output. Two arms that differ only in adapter or
quantization must never share a cache entry.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .base import LLMClient
from ..schemas import LLMResponse


def cache_key(*, model: str, adapter: str | None, quantization: str | None, prompt: str,
              system: str | None, max_tokens: int, temperature: float, seed: int | None) -> str:
    payload = json.dumps({
        "model": model, "adapter": adapter, "quantization": quantization,
        "prompt": prompt, "system": system, "max_tokens": max_tokens,
        "temperature": temperature, "seed": seed,
    }, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CachedClient:
    """Wraps any LLMClient. On a cache hit, return the stored LLMResponse; otherwise call the
    inner client, store the response under cache_key(...), and return it.

    `identity` carries model, adapter, and quantization of the inner client.
    Open question: append-only JSONL versus one file per key (JSONL is simpler to sync to Drive).
    """

    def __init__(self, inner: LLMClient, cache_dir: Path, identity: dict[str, Any]):
        raise NotImplementedError

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        raise NotImplementedError
