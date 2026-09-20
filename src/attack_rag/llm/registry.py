"""Config-driven client factory. Swapping models is a config change plus, at most, one new file here."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import LLMClient


def get_client(llm_cfg: dict[str, Any], cache_dir: Path | None = None) -> LLMClient:
    """Build the client named in the config. When cache_dir is given, wrap it in CachedClient."""
    provider = llm_cfg.get("provider")
    if provider == "local":
        from .local_client import LocalClient
        client = LocalClient(
            model=llm_cfg["model"],
            quantization=llm_cfg.get("quantization"),
            adapter_path=llm_cfg.get("adapter_path"),
        )
    elif provider == "anthropic":
        from .anthropic_client import AnthropicClient
        client = AnthropicClient(model=llm_cfg["model"])
    else:
        raise ValueError(f"Unknown LLM provider: {provider!r}")

    if cache_dir is not None:
        from .cache import CachedClient
        identity = {
            "model": llm_cfg["model"],
            "adapter": llm_cfg.get("adapter_path"),
            "quantization": llm_cfg.get("quantization"),
        }
        return CachedClient(client, cache_dir, identity)
    return client
