"""Placeholder for a commercial reference model. Not implemented and not used.

It is outside the controlled comparison (proposal Section 3: one base model in every condition) and was the
first item to cut if scope or budget tightened. It would require the `reference` extra.
"""
from __future__ import annotations

from ..schemas import LLMResponse


class AnthropicClient:
    """Placeholder with the same interface as the other clients. Both methods raise NotImplementedError."""
    name = "anthropic"

    def __init__(self, model: str):
        # TODO: read ANTHROPIC_API_KEY from the environment; do not hardcode or log it.
        # Before any full run, estimate cost: items x calls per item x tokens per call x price per token.
        # Set a spending cap in the provider console, and route every call through CachedClient.
        raise NotImplementedError

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None) -> LLMResponse:
        # TODO: not every provider honours `seed`; record what was actually applied.
        raise NotImplementedError
