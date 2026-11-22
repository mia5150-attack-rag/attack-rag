"""Response cache for model calls (proposal Section 5, compute budget).

What it does. It saves every model response to disk under a key computed from the request. When the same
request is made again, the saved response is returned and the model is not called. Reruns and
re-analysis then cost no GPU time or API money.

Why the key matters for the study. The key covers everything that can change an answer: model, adapter,
quantization, attention backend, prompt, system text, answer-length limit, temperature and seed. Two conditions that differ
in any of these can never share a cached answer. This protects the comparison between the frozen and the
LoRA/PEFT-adapted model, which must differ in the adapter only (D7, D17).

Storage: one JSON file per key in the cache directory.
Terms are defined in docs/GLOSSARY.md.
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
              system: str | None, max_tokens: int, temperature: float, seed: int | None,
              attention_backend: str = "auto") -> str:
    """The cache key of one request: a SHA-256 hash of every input that can change the output.

    The inputs are written as JSON with sorted keys, so the same request always gives the same key.
    """
    payload = json.dumps({
        "model": model, "adapter": adapter, "quantization": quantization,
        "prompt": prompt, "system": system, "max_tokens": max_tokens,
        "temperature": temperature, "seed": seed,
        "attention_backend": attention_backend,
    }, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CachedClient:
    """A model client with a cache in front of it.

    It wraps any model client (LLMClient) and offers the same generate() call, so the pipelines do not
    know whether a cache is in use. On a cache hit it returns the stored response. Otherwise it calls the
    wrapped client, stores the response under cache_key(...) and returns it.

    `identity` holds the model, adapter, quantization and attention backend. They enter every key.

    Storage is one file per key. Author to confirm: the earlier version of this note left open whether
    one append-only JSONL file would be better, because it is simpler to sync to Drive.
    """

    def __init__(self, inner: LLMClient, cache_dir: Path, identity: dict[str, Any]):
        self.inner = inner
        self.cache_dir = Path(cache_dir)
        # Create the cache directory if it does not exist yet.
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.identity = dict(identity)
        # The execution identity values that go into every key.
        self.model = str(identity.get("model", ""))
        self.adapter = identity.get("adapter")
        self.quantization = identity.get("quantization")
        self.attention_backend = identity.get("attention_backend", "auto")
        self.execution_facts = getattr(inner, "execution_facts", {})
        # Report the wrapped client's name, so run records look the same with and without the cache.
        self.name = getattr(inner, "name", "cached")

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        """Return the response for this request, from the cache when it is there, otherwise from the model."""
        # Step 1. Compute the key from the wrapped client's identity and this request.
        key = cache_key(
            model=self.model,
            adapter=self.adapter,
            quantization=self.quantization,
            prompt=prompt,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            seed=seed,
            attention_backend=self.attention_backend,
        )
        entry_path = self.cache_dir / f"{key}.json"
        # Step 2. Cache hit: rebuild the response from the stored file. The model is not called.
        # The stored token counts are those of the original call.
        if entry_path.is_file():
            data = json.loads(entry_path.read_text(encoding="utf-8"))
            return LLMResponse(
                text=data["text"],
                model=data["model"],
                usage=data.get("usage", {}),
                adapter=data.get("adapter"),
                quantization=data.get("quantization"),
            )

        # Step 3. Cache miss: call the model.
        resp = self.inner.generate(
            prompt,
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            seed=seed,
        )
        # Step 4. Store the response for next time.
        payload = {
            "key": key,
            "text": resp.text,
            "model": resp.model,
            "usage": dict(resp.usage),
            "adapter": resp.adapter,
            "quantization": resp.quantization,
        }
        # Write to a temporary file first and then rename it. A session that ends mid-write can then
        # never leave a half-written entry under the real name.
        tmp_path = self.cache_dir / f"{key}.tmp"
        tmp_path.write_text(json.dumps(payload), encoding="utf-8")
        os.replace(tmp_path, entry_path)
        return resp
