"""Local open-weight client (fine-tuning path, optional adapter path). Requires the `tune` extra."""
from __future__ import annotations

from ..schemas import LLMResponse


class LocalClient:
    name = "local"

    def __init__(self, model: str, adapter_path: str | None = None):
        # adapter_path=None gives the frozen arm; a LoRA/PEFT path gives the tuned arm,
        # on the SAME base model, so the comparison isolates the tuning.
        raise NotImplementedError

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None) -> LLMResponse:
        raise NotImplementedError
