"""Opt-in Qwen2 SDPA path tested by the synthetic T4 diagnostic.

Uses public Transformers attention/mask registries, not a library monkeypatch.
Preserves SDPA masking and scaling; repeats KV heads explicitly so PyTorch can
use its efficient backend without enable_gqa. No silent math-kernel fallback.
Reference interface: transformers v5.0.0 docs/source/en/attention_interface.md.
"""
from __future__ import annotations

BACKEND = "attack_rag_efficient_sdpa_v1"


def require_cuda(query):
    if query.device.type != "cuda":
        raise RuntimeError("efficient_sdpa requires CUDA; no automatic fallback")


def efficient_attention(module, query, key, value, attention_mask, dropout=0.0,
                        scaling=None, is_causal=None, **kwargs):
    import torch
    from torch.nn.attention import SDPBackend, sdpa_kernel

    require_cuda(query)
    if kwargs.get("output_attentions", False):
        raise ValueError("efficient_sdpa does not return attention weights")
    heads, kv_heads = query.shape[1], key.shape[1]
    if kv_heads != value.shape[1] or heads % kv_heads:
        raise ValueError("incompatible query/key/value head counts")
    groups = heads // kv_heads
    if groups != 1:
        key = key.repeat_interleave(groups, dim=1)
        value = value.repeat_interleave(groups, dim=1)

    causal = getattr(module, "is_causal", True) if is_causal is None else is_causal
    # A one-token cached decode attends to all preceding keys. Non-square
    # multi-token cached input needs the registered SDPA mask, not a naive triangle.
    if attention_mask is None and causal and 1 < query.shape[2] != key.shape[2]:
        raise ValueError("cached multi-token attention requires an explicit causal mask")
    causal = bool(causal and attention_mask is None and query.shape[2] > 1)
    with sdpa_kernel(backends=[SDPBackend.EFFICIENT_ATTENTION]):
        result = torch.nn.functional.scaled_dot_product_attention(
            query, key, value, attn_mask=attention_mask, dropout_p=dropout,
            scale=scaling, is_causal=causal,
        )
    return result.transpose(1, 2).contiguous(), None


def register_backend(transformers_mod):
    """Register the attention function and standard SDPA mask together."""
    from transformers.masking_utils import sdpa_mask

    transformers_mod.AttentionInterface.register(BACKEND, efficient_attention)
    transformers_mod.AttentionMaskInterface.register(BACKEND, sdpa_mask)
    return BACKEND
