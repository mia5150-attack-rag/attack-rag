"""What these tests check: the RAG condition (pipeline/rag.py) and the routine that fills the token budget,
which the RAG and no-retrieval conditions share (D12, D38). They run without the project's capture data, a
model or a GPU.

Tests for pipeline/rag.py and the budget packer shared by the RAG and no-retrieval arms (D12).
"""
import random

import pytest

from attack_rag.pipeline.prompt import format_context, pack_to_budget
from attack_rag.pipeline.rag import RagPipeline
from attack_rag.pipeline.unguided import UnguidedPipeline
from attack_rag.schemas import LLMResponse, LogChunk, RetrievedChunk

PROMPT = "Question:\n{query}\n\nLog events:\n{evidence}\n"
ANSWER = "Summary: a dump of LSASS.\nTechniques:\nT1003.001 | OS Credential Dumping: LSASS Memory\n"


def chunk(i, capture="cap-a", words=10):
    return LogChunk(f"event:{capture}-{i}", capture, " ".join(f"w{i}" for _ in range(words)), {"capture_id": capture})


def words(text):
    return len(text.split())


class FakeLLM:
    name = "fake"

    def __init__(self):
        self.prompts = []

    def generate(self, prompt, *, system=None, max_tokens=1024, temperature=0.0, seed=None):
        self.prompts.append(prompt)
        return LLMResponse(text=ANSWER, model="fake", usage={"prompt_tokens": words(prompt), "completion_tokens": 9})


class FakeEmbedder:
    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


class FakeStore:
    def __init__(self, chunks):
        self.chunks, self.calls = chunks, []

    def query(self, embedding, top_k, capture_ids=None):
        self.calls.append((top_k, tuple(capture_ids)))
        hits = [c for c in self.chunks if c.capture_id in capture_ids][:top_k]
        return [RetrievedChunk(c, 1.0 - i / 100) for i, c in enumerate(hits)]


def reference_pack(chunks, count, budget):
    """The rule as first written in UnguidedPipeline: recount the whole context for every chunk."""
    selected = []
    for c in chunks:
        if c.text.strip() and count(format_context([RetrievedChunk(x, 0.0) for x in (*selected, c)])) <= budget:
            selected.append(c)
    return selected


# --- packer -----------------------------------------------------------------

def test_packer_matches_the_reference_rule_on_random_inputs():
    rng = random.Random(3)
    for trial in range(40):
        chunks = [chunk(i, words=rng.choice([1, 3, 8, 20, 60, 200])) for i in range(rng.randrange(1, 80))]
        budget = rng.choice([5, 40, 150, 600])
        for count in (words, lambda t: (len(t) + 3) // 4):
            got = pack_to_budget(chunks, count, budget)
            assert [c.chunk_id for c in got] == [c.chunk_id for c in reference_pack(chunks, count, budget)], trial
            assert not got or count(format_context([RetrievedChunk(c, 0.0) for c in got])) <= budget


def test_packer_skips_a_large_chunk_and_keeps_order_and_whole_text():
    chunks = [chunk(0, words=5), chunk(1, words=500), chunk(2, words=5), LogChunk("event:e", "cap-a", "  ", {})]
    got = pack_to_budget(chunks, words, 30)
    assert [c.chunk_id for c in got] == ["event:cap-a-0", "event:cap-a-2"]
    assert got[0].text == chunks[0].text
    with pytest.raises(ValueError):
        pack_to_budget(chunks, words, 0)


def test_packer_counts_each_chunk_once_and_stops_when_full():
    calls = []

    def counting(text):
        calls.append(text)
        return words(text)

    chunks = [chunk(i, words=9) for i in range(1000)]  # each block renders as 10 words
    got = pack_to_budget(chunks, counting, 50)
    assert len(got) == 5 and len(calls) < 20  # the walk stops at the budget instead of scanning 1,000 chunks


# --- RAG pipeline -----------------------------------------------------------

def make(store_chunks, **kw):
    llm, store = FakeLLM(), FakeStore(store_chunks)
    return RagPipeline(FakeEmbedder(), store, llm, PROMPT, top_k=kw.pop("top_k", 5), seed=42, **kw), llm, store


def test_answer_retrieves_in_scope_and_fills_the_result():
    chunks = [chunk(i) for i in range(8)] + [chunk(i, capture="cap-b") for i in range(8)]
    rag, llm, store = make(chunks)
    result = rag.answer("what happened?", ("cap-a",))
    assert store.calls == [(5, ("cap-a",))]
    assert result.system == "rag" and result.evidence_chunk_ids == tuple(f"event:cap-a-{i}" for i in range(5))
    assert result.answer_items[0].pair() == ("T1003.001", "OS Credential Dumping: LSASS Memory")
    assert result.summary == "a dump of LSASS." and result.usage["completion_tokens"] == 9
    prompt = llm.prompts[0]
    assert "what happened?" in prompt and "[1]\nw0 w0" in prompt
    assert "cap-a" not in prompt and "event:" not in prompt  # no capture or chunk ids in the prompt


def test_budget_packs_candidates_in_rank_order():
    rag, llm, _ = make([chunk(i, words=9) for i in range(8)], top_k=8, token_budget=30, count_tokens=words)
    result = rag.answer("q", ("cap-a",))
    assert result.evidence_chunk_ids == ("event:cap-a-0", "event:cap-a-1", "event:cap-a-2")
    assert words(format_context(rag.retrieve_context("q", ("cap-a",)))) <= 30


def test_both_arms_fill_the_same_budget_with_the_same_packer():
    chunks = [chunk(i, words=9) for i in range(30)]
    rag, _, _ = make(chunks, top_k=30, token_budget=50, count_tokens=words)
    unguided = UnguidedPipeline(FakeLLM(), PROMPT, lambda cid: chunks, token_budget=50, sample_seed=1, seed=42,
                                count_tokens=words)
    a, b = rag.answer("q", ("cap-a",)), unguided.answer("q", ("cap-a",))
    assert len(a.evidence_chunk_ids) == len(b.evidence_chunk_ids) == 5
    assert set(a.evidence_chunk_ids) != set(b.evidence_chunk_ids)  # same amount, chosen differently


def test_custom_retriever_replaces_the_dense_step():
    ranked = [RetrievedChunk(chunk(i), 0.5) for i in (7, 3)]
    rag = RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1, retriever=lambda q, caps: ranked,
                      method="hybrid")
    assert rag.answer("q", ("cap-a",)).evidence_chunk_ids == ("event:cap-a-7", "event:cap-a-3")


def test_guards():
    rag, _, _ = make([chunk(0)])
    with pytest.raises(ValueError):
        rag.answer("q", None)  # no scope
    with pytest.raises(ValueError):
        RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1)  # dense without embedder and store
    leaky = RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1,
                        retriever=lambda q, caps: [RetrievedChunk(chunk(0, capture="cap-b"), 1.0)])
    with pytest.raises(ValueError):
        leaky.answer("q", ("cap-a",))
    twice = RagPipeline(None, None, FakeLLM(), PROMPT, top_k=5, seed=1,
                        retriever=lambda q, caps: [RetrievedChunk(chunk(0), 1.0)] * 2)
    with pytest.raises(ValueError):
        twice.answer("q", ("cap-a",))


def test_no_hits_still_asks_the_model_with_empty_evidence():
    rag, llm, _ = make([])
    result = rag.answer("q", ("cap-a",))
    assert result.evidence_chunk_ids == () and "Log events:\n\n" in llm.prompts[0]


# --- no-retrieval arm: one sample per capture -------------------------------

def test_unguided_sample_is_computed_once_per_capture():
    loads = []

    def events(cid):
        loads.append(cid)
        return [chunk(i, capture=cid, words=9) for i in range(20)]

    arm = UnguidedPipeline(FakeLLM(), PROMPT, events, token_budget=50, sample_seed=1, seed=42, count_tokens=words)
    first = arm.answer("q1", ("cap-a",)).evidence_chunk_ids
    assert arm.answer("q2", ("cap-a",)).evidence_chunk_ids == first and loads == ["cap-a"]
    arm.answer("q3", ("cap-b",))
    assert loads == ["cap-a", "cap-b"] and arm.answer("q4", ("cap-a",)).evidence_chunk_ids == first
