"""The attention setting of the reported model runs, `llm.attention_backend=efficient_sdpa` (report Appendix C,
"the efficient_sdpa attention setting"; D5 for the frozen configuration, D19 for the T4 reference environment).

Attention is the step in which the model relates every token of the prompt to every other token; its memory use
grows with prompt length. With the library's default attention path, Qwen2.5-7B ran out of memory on one T4 at the
longer evidence budget tried in development (docs/CONFIGURATION_FREEZE_REVIEW.md; docs/handoff.md, entries of
2026-11-22). This file supplies an
alternative path that asks PyTorch for its memory-efficient attention routine and refuses any other. It changes
how the attention step is computed, not the model's weights, the prompt or the generation settings. It is used by
llm/local_client.py when the setting is `efficient_sdpa`; the default setting, `auto`, does not use this file. The
same setting was used for all three model conditions of the test run (D5, D7).

SDPA is PyTorch's scaled dot-product attention function. Original note by the author follows.

Opt-in Qwen2 SDPA path tested by the synthetic T4 diagnostic.

Uses public Transformers attention/mask registries, not a library monkeypatch.
Preserves SDPA masking and scaling; repeats KV heads explicitly so PyTorch can
use its efficient backend without enable_gqa. No silent math-kernel fallback.
Reference interface: transformers v5.0.0 docs/source/en/attention_interface.md.
"""
from __future__ import annotations

# The name under which the attention function below is registered with the Transformers library.
BACKEND = "attack_rag_efficient_sdpa_v1"


def require_cuda(query):
    """Stop unless the computation is on a GPU. The setting is defined for the GPU only, and the run must not
    continue silently on another path."""
    if query.device.type != "cuda":
        raise RuntimeError("efficient_sdpa requires CUDA; no automatic fallback")


def efficient_attention(module, query, key, value, attention_mask, dropout=0.0,
                        scaling=None, is_causal=None, **kwargs):
    """The attention step, computed with PyTorch's memory-efficient routine only.

    The Transformers library calls this function in place of its own attention step, once per layer. `query`,
    `key` and `value` are the three inputs of attention, each split across attention heads; `attention_mask` says
    which tokens may attend to which. Returns the attention output in the layout the library expects, and no
    attention weights.
    """
    import torch
    from torch.nn.attention import SDPBackend, sdpa_kernel

    # Step 1. Refuse what this path does not support: a run without a GPU, and a request for the attention
    # weights themselves.
    require_cuda(query)
    if kwargs.get("output_attentions", False):
        raise ValueError("efficient_sdpa does not return attention weights")
    # Step 2. Give keys and values as many heads as the queries have. Qwen2 shares each key and value head
    # between several query heads; here each is repeated so that the head counts match.
    heads, kv_heads = query.shape[1], key.shape[1]
    if kv_heads != value.shape[1] or heads % kv_heads:
        raise ValueError("incompatible query/key/value head counts")
    groups = heads // kv_heads
    if groups != 1:
        key = key.repeat_interleave(groups, dim=1)
        value = value.repeat_interleave(groups, dim=1)

    # Step 3. Decide how the rule that a token attends only to earlier tokens (causal attention) is applied:
    # by the mask the library supplies, or, when there is none, by PyTorch's own causal option.
    causal = getattr(module, "is_causal", True) if is_causal is None else is_causal
    # A one-token cached decode attends to all preceding keys. Non-square
    # multi-token cached input needs the registered SDPA mask, not a naive triangle.
    if attention_mask is None and causal and 1 < query.shape[2] != key.shape[2]:
        raise ValueError("cached multi-token attention requires an explicit causal mask")
    causal = bool(causal and attention_mask is None and query.shape[2] > 1)
    # Step 4. Compute attention with the memory-efficient routine as the only one allowed. If PyTorch cannot
    # use it, the call fails instead of switching to another routine.
    with sdpa_kernel(backends=[SDPBackend.EFFICIENT_ATTENTION]):
        result = torch.nn.functional.scaled_dot_product_attention(
            query, key, value, attn_mask=attention_mask, dropout_p=dropout,
            scale=scaling, is_causal=causal,
        )
    return result.transpose(1, 2).contiguous(), None


def register_backend(transformers_mod):
    """Register the attention function above with the Transformers library, together with the library's standard
    mask for scaled dot-product attention. Returns the registered name, which llm/local_client.py passes to the
    model."""
    from transformers.masking_utils import sdpa_mask

    transformers_mod.AttentionInterface.register(BACKEND, efficient_attention)
    transformers_mod.AttentionMaskInterface.register(BACKEND, sdpa_mask)
    return BACKEND
