"""What these tests check: the attention setting of the reported runs (llm/efficient_attention.py; report Appendix C).
On small made-up tensors, the function gives the same output as standard attention, refuses inputs it cannot
handle and refuses to run without a GPU. They run on a CPU with a stand-in for the routine selection, and do not test GPU
memory.

CPU semantic tests with a stand-in kernel context, not CUDA acceptance."""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from attack_rag.llm import efficient_attention as candidate


@pytest.fixture
def attention_stack(monkeypatch):
    torch = pytest.importorskip("torch")
    calls = []

    @contextmanager
    def kernel(*, backends):
        calls.append(backends)
        yield

    monkeypatch.setattr(candidate, "require_cuda", lambda q: None)
    monkeypatch.setattr(torch.nn.attention, "sdpa_kernel", kernel)
    return torch, calls


@pytest.mark.parametrize("query_length,key_length,masked", [
    (7, 7, False), (1, 9, False), (3, 9, True), (7, 7, True),
])
def test_causal_prefill_decode_and_explicit_mask(attention_stack, query_length, key_length, masked):
    torch, calls = attention_stack
    generator = torch.Generator().manual_seed(11)
    q = torch.randn(1, 4, query_length, 8, generator=generator)
    k = torch.randn(1, 2, key_length, 8, generator=generator)
    v = torch.randn(1, 2, key_length, 8, generator=generator)
    mask = None
    if masked:
        qpos = torch.arange(key_length-query_length, key_length)[:, None]
        mask = (torch.arange(key_length)[None, :] <= qpos)[None, None, :, :]
        mask[..., 0] = False  # also check a deliberately excluded key
    actual, weights = candidate.efficient_attention(SimpleNamespace(is_causal=True), q, k, v, mask,
                                                    scaling=0.2)
    expected = torch.nn.functional.scaled_dot_product_attention(
        q, k.repeat_interleave(2, dim=1), v.repeat_interleave(2, dim=1),
        attn_mask=mask, is_causal=(mask is None and query_length > 1), scale=0.2,
    ).transpose(1, 2).contiguous()
    torch.testing.assert_close(actual, expected)
    assert weights is None
    assert calls == [[torch.nn.attention.SDPBackend.EFFICIENT_ATTENTION]]


def test_ambiguous_cached_prefill_is_rejected(attention_stack):
    torch, _ = attention_stack
    q = torch.zeros(1, 4, 2, 8)
    kv = torch.zeros(1, 2, 9, 8)
    with pytest.raises(ValueError, match="explicit causal mask"):
        candidate.efficient_attention(SimpleNamespace(is_causal=True), q, kv, kv, None)


def test_cpu_does_not_silently_fallback():
    torch = pytest.importorskip("torch")
    with pytest.raises(RuntimeError, match="requires CUDA"):
        candidate.require_cuda(torch.zeros(1))


def test_registration_includes_standard_sdpa_mask(monkeypatch):
    import sys
    masks = SimpleNamespace(sdpa_mask=object())
    monkeypatch.setitem(sys.modules, "transformers.masking_utils", masks)
    attention, masking = {}, {}
    registry = SimpleNamespace(
        AttentionInterface=SimpleNamespace(register=lambda k, v: attention.update({k: v})),
        AttentionMaskInterface=SimpleNamespace(register=lambda k, v: masking.update({k: v})),
    )
    assert candidate.register_backend(registry) == candidate.BACKEND
    assert attention[candidate.BACKEND] is candidate.efficient_attention
    assert masking[candidate.BACKEND] is masks.sdpa_mask
