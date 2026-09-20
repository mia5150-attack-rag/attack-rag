"""Primary client: a local open-weight model (proposal Section 5, Qwen2.5-7B-Instruct).

Runs on a GPU host (Colab, Kaggle, or the course JupyterHub), with roughly 15 GB per job.
The course handbook lists inference up to about 8B parameters in 4-bit as workable and 7B in
16-bit as beyond that budget, so 4-bit loading is expected. Requires the `local` extra.

Kaggle can offer two GPUs. Use exactly one (set CUDA_VISIBLE_DEVICES=0 before loading). Letting a library
split the model across devices changes speed and numerics, which would confound the comparison.
"""
from __future__ import annotations

from ..schemas import LLMResponse


class LocalClient:
    name = "local"

    def __init__(self, model: str, quantization: str | None = "4bit", adapter_path: str | None = None):
        # adapter_path=None gives the frozen arm. A LoRA/PEFT path gives the tuned arm, on the
        # SAME base model and the SAME quantization, so the comparison isolates the tuning.
        # TODO: verify the 4-bit stack installs and runs on the target GPU host before relying on it.
        raise NotImplementedError

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None) -> LLMResponse:
        # TODO: return LLMResponse with model, adapter, quantization, and token usage filled in.
        raise NotImplementedError
