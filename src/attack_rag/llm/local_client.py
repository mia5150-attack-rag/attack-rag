"""The model client used in the study: a local open-weight model, Qwen2.5-7B-Instruct (proposal Section 3).

Where it runs. On one GPU of the reference platform (Kaggle T4, about 15 GB of memory per job; D19). The
model is loaded in 4-bit. Earlier short trials fit, but the Nov 22 6,000-token pilot exhausted memory.
Weight memory alone does not establish that longer inputs fit. The same
loading is used in every condition, because a different quantization would confound the comparison (D17).
Requires the `local` extra.

One GPU only. Kaggle can offer two GPUs. Exactly one is used (CUDA_VISIBLE_DEVICES=0 is set before loading).
Letting a library split the model across devices changes speed and numerics, which would also confound the
comparison.

A LoRA/PEFT adapter can be loaded on top of the base model through `adapter_path`. That is the fine-tuned
condition of the proposal; with no adapter the model is frozen.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import os
from typing import Any

from ..schemas import LLMResponse

# The loading modes accepted. None, 'none' and '16bit' all mean no quantization.
_SUPPORTED_QUANTIZATIONS = frozenset({None, "none", "16bit", "4bit", "8bit"})


def _build_quantization_config(quantization: str | None, transformers_mod: Any, torch_mod: Any) -> Any:
    """The quantization settings for loading the model, or None for unquantized loading.

    4-bit uses the NF4 scheme with double quantization and 16-bit floating-point computation, the standard
    QLoRA setting and the one used in the trial (D17). Quantized loading needs a GPU.
    """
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
    """Wrap the prompt in the chat format the model was trained on.

    Instruct models expect their input marked up as a conversation (system and user turns). The tokenizer
    supplies that template. Without a template, the plain text is used.
    """
    messages = []
    if system is not None:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    if hasattr(tokenizer, "apply_chat_template") and getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return f"{system}\n\n{prompt}" if system is not None else prompt


class LocalClient:
    """Loads the model once and answers prompts with it. Follows the LLMClient interface (llm/base.py)."""
    name = "local"

    def __init__(self, model: str, quantization: str | None = "4bit", adapter_path: str | None = None,
                 attention_backend: str = "auto"):
        """Load the tokenizer and the model.

        model is the model's name on the Hugging Face hub. quantization is '4bit', '8bit' or none.
        adapter_path, when given, is a LoRA/PEFT adapter loaded on top of the base model.
        """
        if attention_backend not in ("auto", "efficient_sdpa"):
            raise ValueError("attention_backend must be 'auto' or 'efficient_sdpa'")
        if quantization not in _SUPPORTED_QUANTIZATIONS:
            raise ValueError(
                f"Unsupported quantization {quantization!r}; expected one of {sorted(q for q in _SUPPORTED_QUANTIZATIONS if q is not None)} or None"
            )

        # Use one GPU only (see the note at the top of this file). An existing setting is respected.
        os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")
        # The GPU libraries are imported here, so the rest of the project works without them.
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
        self.attention_backend = attention_backend
        self.execution_facts = {"attention_backend_requested": attention_backend}

        self.tokenizer = transformers.AutoTokenizer.from_pretrained(model)
        # The name of the data-type argument changed between major versions of the transformers library.
        major = int(str(transformers.__version__).split(".")[0])
        dtype_key = "dtype" if major >= 5 else "torch_dtype"
        kwargs: dict[str, Any] = {}
        # On a GPU, place the whole model on the first device and compute in 16-bit floating point.
        if torch.cuda.is_available():
            kwargs["device_map"] = {"": 0}
            kwargs[dtype_key] = torch.float16

        # Add the quantization settings, if any.
        qconfig = _build_quantization_config(quantization, transformers, torch)
        if qconfig is not None:
            kwargs["quantization_config"] = qconfig

        if attention_backend == "efficient_sdpa":
            if not torch.cuda.is_available():
                raise RuntimeError("efficient_sdpa requires a CUDA GPU")
            if str(transformers.__version__) != "5.0.0":
                raise RuntimeError("efficient_sdpa is validated against Transformers 5.0.0 only")
            from .efficient_attention import register_backend
            kwargs["attn_implementation"] = register_backend(transformers)

        loaded_model = transformers.AutoModelForCausalLM.from_pretrained(model, **kwargs)
        config = getattr(loaded_model, "config", None)
        actual_attention = getattr(config, "_attn_implementation", None)
        if attention_backend == "efficient_sdpa":
            if getattr(config, "model_type", None) != "qwen2":
                raise RuntimeError("efficient_sdpa candidate supports Qwen2 models only")
            if actual_attention != kwargs["attn_implementation"]:
                raise RuntimeError("model did not select the requested attention implementation")
        self.execution_facts.update(
            attention_implementation=actual_attention,
            model_revision=getattr(config, "_commit_hash", None),
            transformers_version=str(transformers.__version__),
        )
        # The fine-tuned condition: load the LoRA/PEFT adapter on top of the base model.
        if adapter_path is not None:
            try:
                from peft import PeftModel
            except ImportError as exc:
                raise ImportError(
                    "Loading adapter_path requires the 'tune' extra (peft)"
                ) from exc
            loaded_model = PeftModel.from_pretrained(loaded_model, adapter_path)

        # Inference mode: the model is only used to generate, never trained here.
        loaded_model.eval()
        self.model = loaded_model

    def count_tokens(self, text: str) -> int:
        """The number of model tokens in a text, without the special start and end tokens.

        Both model conditions use this count to fill the same token budget (D12).
        """
        encoded = self.tokenizer(text, add_special_tokens=False)
        return len(encoded["input_ids"])

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        """Generate one answer and return it with the model's name and the token counts.

        Temperature 0 uses greedy token selection. Hardware, kernel and library
        changes can still change numerical results, so record the execution path.
        """
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        if temperature < 0:
            raise ValueError("temperature must be non-negative")

        # Fix the random seed. It matters only when temperature is above 0.
        if seed is not None:
            self._torch.manual_seed(seed)
            if self._torch.cuda.is_available():
                self._torch.cuda.manual_seed_all(seed)

        # Wrap the prompt in the model's chat format and convert it to tokens on the model's device.
        rendered = _format_chat_prompt(self.tokenizer, prompt, system)
        inputs = self.tokenizer(rendered, return_tensors="pt")
        device = getattr(self.model, "device", None)
        if device is not None and hasattr(inputs, "to"):
            inputs = inputs.to(device)

        # Answer-length limit, and sampling only when temperature is above 0.
        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": max_tokens,
            "do_sample": temperature > 0.0,
        }
        if temperature > 0.0:
            gen_kwargs["temperature"] = temperature

        # Run the model.
        with self._torch.inference_mode():
            output_ids = self.model.generate(**inputs, **gen_kwargs)

        # The output holds the prompt followed by the answer. Keep the answer part only, and count both for
        # the compute record.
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
