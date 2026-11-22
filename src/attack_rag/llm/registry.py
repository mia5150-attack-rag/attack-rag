"""Builds the model client named in the configuration.

Changing the model is then a change to configs/default.yaml and, at most, one new client file. Used by
scripts/run_eval.py.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import LLMClient


def get_client(llm_cfg: dict[str, Any], cache_dir: Path | None = None) -> LLMClient:
    """Return the model client for the `llm` section of the configuration.

    provider 'local' gives the open-weight model run on the GPU (Qwen2.5-7B-Instruct, the base model of
    every condition). provider 'anthropic' is a reference client that is not part of the comparison and is
    not implemented. When cache_dir is given, the client is wrapped in the response cache.
    """
    provider = llm_cfg.get("provider")
    # The client libraries are imported only when needed, so a machine without a GPU stack can still run the
    # tests.
    if provider == "local":
        from .local_client import LocalClient
        client = LocalClient(
            model=llm_cfg["model"],
            quantization=llm_cfg.get("quantization"),
            adapter_path=llm_cfg.get("adapter_path"),
            attention_backend=llm_cfg.get("attention_backend", "auto"),
        )
    elif provider == "anthropic":
        from .anthropic_client import AnthropicClient
        client = AnthropicClient(model=llm_cfg["model"])
    else:
        raise ValueError(f"Unknown LLM provider: {provider!r}")

    # The cache key must include how the model was loaded: model, adapter and quantization (see
    # llm/cache.py).
    if cache_dir is not None:
        from .cache import CachedClient
        identity = {
            "model": llm_cfg["model"],
            "adapter": llm_cfg.get("adapter_path"),
            "quantization": llm_cfg.get("quantization"),
            "attention_backend": llm_cfg.get("attention_backend", "auto"),
        }
        return CachedClient(client, cache_dir, identity)
    return client
