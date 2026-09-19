"""The only model-facing interface. Retrieval, prompting, attribution, and evaluation
depend on this Protocol and never on a vendor SDK."""
from __future__ import annotations

from typing import Protocol

from ..schemas import LLMResponse


class LLMClient(Protocol):
    name: str

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        seed: int | None = None,
    ) -> LLMResponse:
        """Send a prompt, return text. Must record model identifier and token usage."""
        ...
