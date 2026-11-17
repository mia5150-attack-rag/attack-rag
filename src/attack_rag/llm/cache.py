"""Response cache. Saves every model response to disk so reruns and re-analysis cost no GPU time or API money.

The key covers everything that can change an output. Two arms that differ only in adapter or
quantization must never share a cache entry.
"""
from __future__ import annotations

import hashlib
import json
import os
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
        self.inner = inner
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.identity = dict(identity)
        self.model = str(identity.get("model", ""))
        self.adapter = identity.get("adapter")
        self.quantization = identity.get("quantization")
        self.name = getattr(inner, "name", "cached")

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        key = cache_key(
            model=self.model,
            adapter=self.adapter,
            quantization=self.quantization,
            prompt=prompt,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            seed=seed,
        )
        entry_path = self.cache_dir / f"{key}.json"
        if entry_path.is_file():
            data = json.loads(entry_path.read_text(encoding="utf-8"))
            return LLMResponse(
                text=data["text"],
                model=data["model"],
                usage=data.get("usage", {}),
                adapter=data.get("adapter"),
                quantization=data.get("quantization"),
            )

        resp = self.inner.generate(
            prompt,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            seed=seed,
        )
        payload = {
            "key": key,
            "text": resp.text,
            "model": resp.model,
            "usage": dict(resp.usage),
            "adapter": resp.adapter,
            "quantization": resp.quantization,
        }
        tmp_path = self.cache_dir / f"{key}.tmp"
        tmp_path.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp_path, entry_path)
        return resp
