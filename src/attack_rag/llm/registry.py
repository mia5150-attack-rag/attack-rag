"""Config-driven client factory. Swapping models is a config change plus, at most, one new file here."""
from __future__ import annotations

from typing import Any

from .base import LLMClient


def get_client(llm_cfg: dict[str, Any]) -> LLMClient:
    provider = llm_cfg.get("provider")
    if provider == "anthropic":
        from .anthropic_client import AnthropicClient
        return AnthropicClient(model=llm_cfg["model"])
    if provider == "local":
        from .local_client import LocalClient
        return LocalClient(model=llm_cfg["model"], adapter_path=llm_cfg.get("adapter_path"))
    raise ValueError(f"Unknown LLM provider: {provider!r}")
