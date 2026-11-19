"""Primary client: a local open-weight model (proposal Section 5, Qwen2.5-7B-Instruct).

Runs on a GPU host (Colab, Kaggle, or the course JupyterHub), with roughly 15 GB per job.
The course handbook lists inference up to about 8B parameters in 4-bit as workable and 7B in
16-bit as beyond that budget, so 4-bit loading is expected. Requires the `local` extra.

Kaggle can offer two GPUs. Use exactly one (set CUDA_VISIBLE_DEVICES=0 before loading). Letting a library
split the model across devices changes speed and numerics, which would confound the comparison.
"""
from __future__ import annotations

import os
from typing import Any

from ..schemas import LLMResponse

_SUPPORTED_QUANTIZATIONS = frozenset({None, "none", "16bit", "4bit", "8bit"})


def _build_quantization_config(quantization: str | None, transformers_mod: Any, torch_mod: Any) -> Any:
    """Return a BitsAndBytesConfig for 4-bit/8-bit loading, or None for unquantized loading."""
    if quantization in (None, "none", "16bit"):
        return None
    if not torch_mod.cuda.is_available():
        raise RuntimeError(f"Quantization {quantization!r} requires a CUDA GPU")
    bnb_cls = transformers_mod.BitsAndBytesConfig
    if quantization == "4bit":
        return bnb_cls(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch_mod.float16,
        )
    return bnb_cls(load_in_8bit=True)


def _format_chat_prompt(tokenizer: Any, prompt: str, system: str | None) -> str:
    """Apply the tokenizer's chat template when available, falling back to plain text."""
    messages = []
    if system is not None:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    if hasattr(tokenizer, "apply_chat_template") and getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return f"{system}\n\n{prompt}" if system is not None else prompt


class LocalClient:
    name = "local"

    def __init__(self, model: str, quantization: str | None = "4bit", adapter_path: str | None = None):
        """Load a local causal LM (optionally 4-bit/8-bit quantized and/or with a PEFT adapter)."""
        if quantization not in _SUPPORTED_QUANTIZATIONS:
            raise ValueError(
                f"Unsupported quantization {quantization!r}; expected one of {sorted(q for q in _SUPPORTED_QUANTIZATIONS if q is not None)} or None"
            )

        os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")
        try:
            import torch
            import transformers
        except ImportError as exc:
            raise ImportError(
                "LocalClient requires the 'local' extra (torch, transformers, accelerate, bitsandbytes)"
            ) from exc

        self._torch = torch
        self.model_name = model
        self.quantization = quantization
        self.adapter_path = adapter_path

        self.tokenizer = transformers.AutoTokenizer.from_pretrained(model)
        major = int(str(transformers.__version__).split(".")[0])
        dtype_key = "dtype" if major >= 5 else "torch_dtype"
        kwargs: dict[str, Any] = {}
        if torch.cuda.is_available():
            kwargs["device_map"] = {"": 0}
            kwargs[dtype_key] = torch.float16

        qconfig = _build_quantization_config(quantization, transformers, torch)
        if qconfig is not None:
            kwargs["quantization_config"] = qconfig

        loaded_model = transformers.AutoModelForCausalLM.from_pretrained(model, **kwargs)
        if adapter_path is not None:
            try:
                from peft import PeftModel
            except ImportError as exc:
                raise ImportError(
                    "Loading adapter_path requires the 'tune' extra (peft)"
                ) from exc
            loaded_model = PeftModel.from_pretrained(loaded_model, adapter_path)

        loaded_model.eval()
        self.model = loaded_model

    def count_tokens(self, text: str) -> int:
        """Count tokens using the loaded model's tokenizer without special tokens."""
        encoded = self.tokenizer(text, add_special_tokens=False)
        return len(encoded["input_ids"])

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        """Generate a completion and return an LLMResponse with model metadata and token usage."""
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        if temperature < 0:
            raise ValueError("temperature must be non-negative")

        if seed is not None:
            self._torch.manual_seed(seed)
            if self._torch.cuda.is_available():
                self._torch.cuda.manual_seed_all(seed)

        rendered = _format_chat_prompt(self.tokenizer, prompt, system)
        inputs = self.tokenizer(rendered, return_tensors="pt")
        device = getattr(self.model, "device", None)
        if device is not None and hasattr(inputs, "to"):
            inputs = inputs.to(device)

        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": max_tokens,
            "do_sample": temperature > 0.0,
        }
        if temperature > 0.0:
            gen_kwargs["temperature"] = temperature

        with self._torch.inference_mode():
            output_ids = self.model.generate(**inputs, **gen_kwargs)

        prompt_len = int(inputs["input_ids"].shape[1])
        new_tokens = output_ids[0, prompt_len:]
        completion_len = int(len(new_tokens))
        text = self.tokenizer.decode(new_tokens, skip_special_tokens=True)

        return LLMResponse(
            text=text,
            model=self.model_name,
            usage={
                "prompt_tokens": prompt_len,
                "completion_tokens": completion_len,
                "total_tokens": prompt_len + completion_len,
            },
            adapter=self.adapter_path,
            quantization=self.quantization,
        )
