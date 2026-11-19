"""What these tests check: the no-retrieval condition (pipeline/unguided.py, D12): the seeded sample within the
token budget, the prompt and the reading of the answer. They run without the project's capture data, a model
or a GPU.

Unit tests for attack_rag.pipeline.unguided.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from attack_rag.pipeline.prompt import load_prompt
from attack_rag.pipeline.unguided import UnguidedPipeline
from attack_rag.schemas import LLMResponse, LogChunk, LogEvent


class _FakeLLM:
    name = "fake"

    def __init__(self, response_text: str):
        self.response_text = response_text
        self.calls = []

    def generate(self, prompt: str, *, system: str | None = None, max_tokens: int = 1024,
                 temperature: float = 0.0, seed: int | None = None) -> LLMResponse:
        self.calls.append({
            "prompt": prompt,
            "system": system,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "seed": seed,
        })
        return LLMResponse(text=self.response_text, model="fake-qwen", usage={"prompt_tokens": 10, "completion_tokens": 5})


def _make_event(capture_id: str, cmd: str, idx: int) -> LogEvent:
    return LogEvent(
        capture_id=capture_id,
        raw={
            "SourceName": "Microsoft-Windows-Security-Auditing",
            "EventID": 4688,
            "Hostname": "SECRET-HOST",
            "CommandLine": cmd,
            "ProcessId": str(1000 + idx),
        },
        log_source="Microsoft-Windows-Security-Auditing",
        host="SECRET-HOST",
    )


def test_unguided_pipeline_samples_deterministically_and_respects_budget():
    events = [_make_event("CAP-SECRET-99", f"cmd_{i}.exe", i) for i in range(10)]
    prompts_dir = Path(__file__).resolve().parents[1] / "prompts"
    prompt_text, _ = load_prompt(prompts_dir, "v0001")

    llm_out = (
        "Summary: Suspicious process creation observed.\n"
        "Techniques:\n"
        "T1059.001 | Command and Scripting Interpreter: PowerShell\n"
    )
    llm1 = _FakeLLM(llm_out)
    llm2 = _FakeLLM(llm_out)

    # Word count proxy: each chunk is ~10 words; budget=25 should fit 2 chunks, not all 10.
    word_count = lambda s: len(s.split())
    p1 = UnguidedPipeline(llm1, prompt_text, lambda cid: events, token_budget=25, sample_seed=7, seed=42, count_tokens=word_count)
    p2 = UnguidedPipeline(llm2, prompt_text, lambda cid: events, token_budget=25, sample_seed=7, seed=42, count_tokens=word_count)

    r1 = p1.answer("Which techniques appear?", capture_ids=["CAP-SECRET-99"])
    r2 = p2.answer("Which techniques appear?", capture_ids=["CAP-SECRET-99"])

    assert r1.evidence_chunk_ids == r2.evidence_chunk_ids
    assert 1 <= len(r1.evidence_chunk_ids) < len(events)
    assert r1.system == "unguided"
    assert r1.summary == "Suspicious process creation observed."
    assert r1.predicted_techniques == ("T1059.001",)
    assert len(r1.answer_items) == 1
    assert r1.answer_items[0].pair() == ("T1059.001", "Command and Scripting Interpreter: PowerShell")

    sent_prompt = llm1.calls[0]["prompt"]
    assert "CAP-SECRET-99" not in sent_prompt
    assert llm1.calls[0]["seed"] == 42


def test_unguided_pipeline_accepts_log_chunks_and_empty_captures():
    chunks = [
        LogChunk("CAP-1:0001", "CAP-1", "powershell.exe -enc AAAA", {"capture_id": "CAP-1"}),
        LogChunk("CAP-1:0002", "CAP-1", "rundll32.exe comsvcs.dll MiniDump", {"capture_id": "CAP-1"}),
    ]
    llm = _FakeLLM("Summary: No attack.\nTechniques:\nNONE\n")
    pipe = UnguidedPipeline(llm, "Q:{query}\nE:{evidence}", lambda cid: chunks if cid == "CAP-1" else [], token_budget=500, sample_seed=1, seed=2)

    res = pipe.answer("Any attack?", capture_ids=["CAP-1"])
    assert set(res.evidence_chunk_ids) == {"CAP-1:0001", "CAP-1:0002"}
    assert "CAP-1:0001" not in llm.calls[0]["prompt"]
    assert res.predicted_techniques == ()

    empty_res = pipe.answer("Any attack?", capture_ids=None)
    assert empty_res.evidence_chunk_ids == ()


def test_unguided_pipeline_rejects_nonpositive_budget():
    with pytest.raises(ValueError):
        UnguidedPipeline(_FakeLLM(""), "{query}{evidence}", lambda cid: [], token_budget=0, sample_seed=1, seed=1)
