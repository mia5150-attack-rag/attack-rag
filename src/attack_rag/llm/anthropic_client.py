"""Commercial-model client (RAG-only path). Requires the `claude` extra."""
from __future__ import annotations

from ..schemas import LLMResponse


class AnthropicClient:
    name = "anthropic"

    def __init__(self, model: str):
        # TODO: read ANTHROPIC_API_KEY from the environment; do not hardcode or log it.
        raise NotImplementedError

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None) -> LLMResponse:
        # TODO: note that not every provider honours `seed`; record what was actually applied.
        raise NotImplementedError
