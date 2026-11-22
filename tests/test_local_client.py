"""What these tests check: the model client for Qwen (llm/local_client.py): quantized loading, the chat format,
seeding and token counts. The model libraries are replaced by stand-ins. They run without the project's
capture data, a model or a GPU.

Unit tests for attack_rag.llm.local_client (mocked torch/transformers/peft).
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from attack_rag.llm.local_client import LocalClient


class _FakeTensor:
    def __init__(self, ids):
        self._ids = ids
        self.shape = (1, len(ids))

    def __getitem__(self, key):
        if isinstance(key, tuple) and len(key) == 2:
            _, col = key
            return self._ids[col]
        return self._ids[key]


class _FakeBatch(dict):
    def to(self, device):
        self["device"] = device
        return self


class _FakeTokenizer:
    chat_template = "fake-template"

    def __init__(self):
        self.last_messages = None

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True):
        self.last_messages = messages
        return " | ".join(f"{m['role']}:{m['content']}" for m in messages)

    def __call__(self, text, return_tensors=None, add_special_tokens=True):
        tokens = text.split()
        if return_tensors == "pt":
            return _FakeBatch({"input_ids": _FakeTensor(tokens)})
        return {"input_ids": tokens}

    def decode(self, token_ids, skip_special_tokens=True):
        return " ".join(token_ids)


class _FakeModel:
    device = "cuda:0"

    def __init__(self):
        self.eval_called = False
        self.generate_calls = []

    def eval(self):
        self.eval_called = True

    def generate(self, **kwargs):
        self.generate_calls.append(kwargs)
        prompt_ids = kwargs["input_ids"]._ids
        return _FakeTensor([*prompt_ids, "Summary:", "ok", "T1003.001"])


class _FakeInferenceMode:
    def __enter__(self):
        return None

    def __exit__(self, *args):
        return False


def _install_fake_stack(monkeypatch, *, cuda_available=True, transformers_version="4.46.0"):
    fake_tok = _FakeTokenizer()
    fake_model = _FakeModel()
    recorded = {"model_kwargs": None, "peft_calls": [], "seeds": []}

    class _FakeTorch:
        float16 = "float16"

        class cuda:
            @staticmethod
            def is_available():
                return cuda_available

            @staticmethod
            def manual_seed_all(seed):
                recorded["seeds"].append(("cuda", seed))

        @staticmethod
        def manual_seed(seed):
            recorded["seeds"].append(("cpu", seed))

        @staticmethod
        def inference_mode():
            return _FakeInferenceMode()

    class _FakeBNB:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class _FakeTransformers:
        __version__ = transformers_version
        BitsAndBytesConfig = _FakeBNB

        class AutoTokenizer:
            @staticmethod
            def from_pretrained(model_name):
                return fake_tok

        class AutoModelForCausalLM:
            @staticmethod
            def from_pretrained(model_name, **kwargs):
                recorded["model_kwargs"] = kwargs
                return fake_model

    class _FakePeftModel:
        @staticmethod
        def from_pretrained(base_model, adapter_path):
            recorded["peft_calls"].append((base_model, adapter_path))
            return base_model

    monkeypatch.setitem(sys.modules, "torch", _FakeTorch)
    monkeypatch.setitem(sys.modules, "transformers", _FakeTransformers)
    monkeypatch.setitem(sys.modules, "peft", SimpleNamespace(PeftModel=_FakePeftModel))
    return fake_tok, fake_model, recorded


def test_local_client_4bit_load_and_generate(monkeypatch):
    fake_tok, fake_model, recorded = _install_fake_stack(monkeypatch)
    client = LocalClient("Qwen/Qwen2.5-7B-Instruct", quantization="4bit", adapter_path=None)

    assert fake_model.eval_called
    assert recorded["model_kwargs"]["device_map"] == {"": 0}
    assert recorded["model_kwargs"]["torch_dtype"] == "float16"
    qcfg = recorded["model_kwargs"]["quantization_config"].kwargs
    assert qcfg["load_in_4bit"] is True
    assert qcfg["bnb_4bit_quant_type"] == "nf4"
    assert qcfg["bnb_4bit_use_double_quant"] is True
    assert qcfg["bnb_4bit_compute_dtype"] == "float16"

    resp = client.generate("analyze this", system="be precise", max_tokens=256, temperature=0.0, seed=42)
    assert resp.text == "Summary: ok T1003.001"
    assert resp.model == "Qwen/Qwen2.5-7B-Instruct"
    assert resp.adapter is None
    assert resp.quantization == "4bit"
    assert resp.usage == {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8}
    assert fake_tok.last_messages == [
        {"role": "system", "content": "be precise"},
        {"role": "user", "content": "analyze this"},
    ]
    assert fake_model.generate_calls[0]["do_sample"] is False
    assert "temperature" not in fake_model.generate_calls[0]
    assert ("cpu", 42) in recorded["seeds"]
    assert ("cuda", 42) in recorded["seeds"]
    assert client.count_tokens("one two three") == 3


def test_local_client_transformers_v5_dtype_and_adapter(monkeypatch):
    _, fake_model, recorded = _install_fake_stack(monkeypatch, transformers_version="5.0.0")
    client = LocalClient("Qwen/Qwen2.5-7B-Instruct", quantization=None, adapter_path="adapters/run1")

    assert "dtype" in recorded["model_kwargs"]
    assert "torch_dtype" not in recorded["model_kwargs"]
    assert "quantization_config" not in recorded["model_kwargs"]
    assert recorded["peft_calls"] == [(fake_model, "adapters/run1")]

    resp = client.generate("hello", temperature=0.3, max_tokens=64)
    assert resp.adapter == "adapters/run1"
    assert resp.quantization is None
    assert fake_model.generate_calls[0]["do_sample"] is True
    assert fake_model.generate_calls[0]["temperature"] == 0.3


def test_local_client_validation_errors(monkeypatch):
    _install_fake_stack(monkeypatch, cuda_available=False)
    with pytest.raises(ValueError):
        LocalClient("Qwen/Qwen2.5-7B-Instruct", quantization="2bit")
    with pytest.raises(RuntimeError):
        LocalClient("Qwen/Qwen2.5-7B-Instruct", quantization="4bit")

    client = LocalClient("Qwen/Qwen2.5-7B-Instruct", quantization=None)
    with pytest.raises(ValueError):
        client.generate("x", max_tokens=0)
    with pytest.raises(ValueError):
        client.generate("x", temperature=-0.1)


def test_efficient_attention_load_is_explicit_and_recorded(monkeypatch):
    from attack_rag.llm import efficient_attention
    _, model, recorded = _install_fake_stack(monkeypatch, transformers_version="5.0.0")
    model.config = SimpleNamespace(model_type="qwen2", _attn_implementation=efficient_attention.BACKEND,
                                   _commit_hash="snapshot")
    monkeypatch.setattr(efficient_attention, "register_backend", lambda _: efficient_attention.BACKEND)
    client = LocalClient("Qwen/Qwen2.5-7B-Instruct", attention_backend="efficient_sdpa")
    assert recorded["model_kwargs"]["attn_implementation"] == efficient_attention.BACKEND
    assert client.execution_facts["model_revision"] == "snapshot"
    assert client.execution_facts["attention_backend_requested"] == "efficient_sdpa"


def test_efficient_attention_refuses_unsupported_version_and_ignored_setting(monkeypatch):
    _install_fake_stack(monkeypatch)
    with pytest.raises(RuntimeError, match="Transformers 5.0.0"):
        LocalClient("qwen", attention_backend="efficient_sdpa")
    _, model, _ = _install_fake_stack(monkeypatch, transformers_version="5.0.0")
    model.config = SimpleNamespace(model_type="qwen2", _attn_implementation="sdpa")
    from attack_rag.llm import efficient_attention
    monkeypatch.setattr(efficient_attention, "register_backend", lambda _: efficient_attention.BACKEND)
    with pytest.raises(RuntimeError, match="did not select"):
        LocalClient("qwen", attention_backend="efficient_sdpa")
    with pytest.raises(ValueError, match="attention_backend"):
        LocalClient("qwen", attention_backend="typo")
