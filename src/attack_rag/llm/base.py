"""The single interface through which the pipelines call a language model (proposal Section 3).

"The generation call sits behind a single interface that does not depend on the model, so we can swap the
underlying model without changing the retrieval, prompting, or evaluation code." This file is that
interface. Retrieval, prompting, answer reading and evaluation depend on it and never on a vendor's library.
"""
from __future__ import annotations

from typing import Protocol

from ..schemas import LLMResponse


class LLMClient(Protocol):
    """What every model client must offer: a name and one generate() call. local_client.py (Qwen) and cache.py
    both follow it.
    """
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
        """Send one prompt and return the model's answer.

        max_tokens is the answer-length limit, temperature 0 means the most likely answer is always chosen,
        and seed fixes any remaining randomness. The returned LLMResponse must name the model and report
        token usage, which feeds the compute accounting.
        """
        ...
