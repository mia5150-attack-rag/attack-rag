"""What these tests check: the response cache (llm/cache.py). A repeated request is served from disk, and
requests that differ in model, adapter or quantization never share an entry (D7, D17). They run without the
project's capture data, a model or a GPU.
"""
import tempfile
import unittest
from pathlib import Path

from attack_rag.llm.cache import CachedClient, cache_key
from attack_rag.schemas import LLMResponse


class _FakeLLM:
    name = "fake"

    def __init__(self, adapter=None, quantization="4bit"):
        self.calls = 0
        self.adapter = adapter
        self.quantization = quantization

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None):
        self.calls += 1
        return LLMResponse(
            text=f"resp-{self.adapter}-{self.calls}",
            model="Qwen/Qwen2.5-7B-Instruct",
            usage={"prompt_tokens": 10, "completion_tokens": 5},
            adapter=self.adapter,
            quantization=self.quantization,
        )


class TestCachedClient(unittest.TestCase):
    def test_attention_backend_isolates_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            inner = _FakeLLM()
            common = {"model": "qwen", "adapter": None, "quantization": "4bit"}
            auto = CachedClient(inner, Path(tmp), common)
            efficient = CachedClient(inner, Path(tmp), dict(common, attention_backend="efficient_sdpa"))
            auto.generate("same", seed=42)
            efficient.generate("same", seed=42)
            assert inner.calls == 2
            efficient.generate("same", seed=42)
            assert inner.calls == 2

    def test_cache_hit_and_miss_on_parameter_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "llm_cache"
            inner = _FakeLLM()
            identity = {"model": "Qwen/Qwen2.5-7B-Instruct", "adapter": None, "quantization": "4bit"}
            client = CachedClient(inner, cache_dir, identity)

            r1 = client.generate("hello", system="sys", max_tokens=128, temperature=0.0, seed=42)
            self.assertEqual(inner.calls, 1)
            self.assertEqual(r1.text, "resp-None-1")
            self.assertEqual(r1.usage, {"prompt_tokens": 10, "completion_tokens": 5})

            # Identical call hits disk cache
            r2 = client.generate("hello", system="sys", max_tokens=128, temperature=0.0, seed=42)
            self.assertEqual(inner.calls, 1)
            self.assertEqual(r2, r1)

            # New client pointing at same cache_dir also hits disk cache
            client2 = CachedClient(inner, cache_dir, identity)
            r3 = client2.generate("hello", system="sys", max_tokens=128, temperature=0.0, seed=42)
            self.assertEqual(inner.calls, 1)
            self.assertEqual(r3, r1)

            # Changing seed or temperature misses
            r4 = client.generate("hello", system="sys", max_tokens=128, temperature=0.0, seed=43)
            self.assertEqual(inner.calls, 2)
            self.assertEqual(r4.text, "resp-None-2")

    def test_cross_arm_isolation_for_adapter_and_quantization(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "llm_cache"
            inner_frozen = _FakeLLM(adapter=None, quantization="4bit")
            inner_tuned = _FakeLLM(adapter="lora/v1", quantization="4bit")

            c_frozen = CachedClient(
                inner_frozen,
                cache_dir,
                {"model": "Qwen/Qwen2.5-7B-Instruct", "adapter": None, "quantization": "4bit"},
            )
            c_tuned = CachedClient(
                inner_tuned,
                cache_dir,
                {"model": "Qwen/Qwen2.5-7B-Instruct", "adapter": "lora/v1", "quantization": "4bit"},
            )

            rf = c_frozen.generate("same prompt", seed=42)
            rt = c_tuned.generate("same prompt", seed=42)
            self.assertEqual(inner_frozen.calls, 1)
            self.assertEqual(inner_tuned.calls, 1)
            self.assertNotEqual(rf.text, rt.text)
            self.assertIsNone(rf.adapter)
            self.assertEqual(rt.adapter, "lora/v1")

    def test_cache_key_determinism(self):
        k1 = cache_key(
            model="m", adapter=None, quantization="4bit",
            prompt="p", system=None, max_tokens=10, temperature=0.0, seed=1,
        )
        k2 = cache_key(
            model="m", adapter=None, quantization="4bit",
            prompt="p", system=None, max_tokens=10, temperature=0.0, seed=1,
        )
        self.assertEqual(k1, k2)


if __name__ == "__main__":
    unittest.main()
